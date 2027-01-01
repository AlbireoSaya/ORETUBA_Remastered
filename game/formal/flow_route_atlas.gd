extends RefCounted
const MapRoute := preload("res://fast/map_route.gd")
var itinerary := {}
## Coordinates and choices belong to a view. Reading and bookmarks belong to the chapter.

const FILE := "route-atlas-r01.json"
const SCHEMA := "wingless-flow-route-atlas/1"
const Ledger := preload("res://fast/ledger.gd")
const Reachability := preload("res://formal/flow_route_reachability.gd")
const StickerOwnership := preload("res://formal/flow_sticker_ownership.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const Takashi := preload("res://formal/takashi_display.gd")
const LOCATED_SECTION := {"id": "located-bookmark", "kind": "history", "label": "当前章节"}

var pages: Array[Dictionary] = []
var _views := {}
var _overrides := {}
var _located := {}
var _reachability: Reachability
var _chapter_stickers := {}
var _entry_nodes := {}
var _prepared_path := ""
var _prepared_digest := ""
var _prepared_history := 0


# The title history worker owns both objects until it is joined. Only the
# installed, pinned atlas is eligible. A changed file, other data root, or
# second use must take the ordinary load_file path, including its fallback.
func prepare_title(path: String, history: RefCounted) -> bool:
	_prepared_history = 0
	if not history.has_chapter_directory() or not FileAccess.file_exists(path):
		return false
	var key := path.substr(Ledger.Data._location(path) + 1)
	var row: Array = Ledger.ROWS.get(key, [])
	if row.is_empty() or Ledger.Data._documents.has(key):
		return false
	var bytes := Ledger.Data.bounded(path, FileAccess.get_size(path), row[0])
	if bytes.is_empty() or not _read_atlas(Ledger.from_bytes(path, bytes),
			history._chapter_directory.chapters, history.pages):
		return false
	_prepared_path = path
	_prepared_digest = row[0]
	_prepared_history = history.get_instance_id()
	return true


func claim_title(path: String, history: RefCounted) -> bool:
	var matches := _prepared_history == history.get_instance_id() and path == _prepared_path \
			and FileAccess.get_sha256(path) == _prepared_digest
	_prepared_history = 0
	return matches


func load_file(path: String, chapters: Dictionary, previous_pages: Array) -> bool:
	_prepared_history = 0
	return _read_atlas(Ledger.document(path), chapters, previous_pages)


func _read_atlas(data: Variant, chapters: Dictionary, previous_pages: Array) -> bool:
	if not data is Dictionary or data.get("schema") != SCHEMA or not data.get("views") is Array \
			or data.views.size() != previous_pages.size():
		return false
	var views := {}
	var catalog: Array[Dictionary] = []
	var slot_ids := {}
	for page: Variant in data.views:
		if not page is Dictionary or not _nonempty(page.get("id")) or not _nonempty(page.get("label")) \
				or not page.get("sections") is Array or page.sections.is_empty() or views.has(page.id) \
				or not previous_pages.any(func(existing: Dictionary) -> bool: return existing.id == page.id):
			return false
		var view := {"sections": [], "placements": [], "edges": [], "allowed": {}, "conditions": {},
			"main": {}, "first_slot": {}}
		var section_ids := {}
		for section: Variant in page.sections:
			if not _read_section(section, chapters, view, slot_ids, section_ids):
				return false
		if not _read_rows(page.get("choices", {}), view.allowed):
			return false
		var primary: Variant = page.get("primary_column", view.placements[0].column)
		if not _grid_index(primary):
			return false
		view["primary_column"] = int(primary)
		view.first_slot.make_read_only()
		views[page.id] = view
		catalog.append({"id": page.id, "label": page.label})
	if not _valid_route_targets(views):
		return false
	var model: Reachability
	if data.has("main_reachability"):
		model = Reachability.new()
		var routes := views.keys().filter(func(page: String) -> bool: return _is_personal(page))
		if not model.configure(data.main_reachability, chapters, routes):
			return false
	itinerary = {}
	pages = catalog
	_views = views
	_reachability = model
	_chapter_stickers = StickerOwnership.from_atlas(data.views)
	_entry_nodes.clear()
	for page: Dictionary in data.views:
		for section: Dictionary in page.sections:
			var entry: String = section.get("route_entry_node", "")
			if section.kind == "main" and not entry.is_empty() and _chapter_stickers.get(entry) == page.id:
				_entry_nodes[page.id] = entry
	_overrides.clear()
	_located.clear()
	return true


func _read_section(section: Variant, chapters: Dictionary, view: Dictionary, slot_ids: Dictionary,
		section_ids: Dictionary) -> bool:
	if not section is Dictionary or not _nonempty(section.get("id")) or section_ids.has(section.id) \
			or section.get("kind") not in ["main", "extra", "handoff"] or not section.get("label", "") is String \
			or not section.get("nodes") is Array or section.nodes.is_empty() or not section.get("edges") is Array:
		return false
	section_ids[section.id] = true
	var heading: Dictionary = section.duplicate(false)
	# The side-story section heading is its opening chapter, except NP's anthology title.
	if section.id.begins_with("OTA:") or section.id.begins_with("Prelude:"):
		var localized: String = ScriptTextFormat.chapter(section.id).get("title","")
		if not localized.is_empty():
			heading["label"] = localized
	heading.erase("nodes")
	heading.erase("edges")
	view.sections.append(heading)
	var nodes := {}
	var cells := {}
	for placement: Variant in section.nodes:
		if not placement is Dictionary or not chapters.has(placement.get("node_id")) \
				or not _nonempty(chapters[placement.node_id].get("title")) or not _nonempty(placement.get("slot_id")) \
				or slot_ids.has(placement.slot_id) or nodes.has(placement.node_id) \
				or not _grid_index(placement.get("column")) or not _grid_index(placement.get("row")):
			return false
		var cell := Vector2i(int(placement.column), int(placement.row))
		if cells.has(cell):
			return false
		cells[cell] = true
		var row: Dictionary = placement.duplicate(false)
		var conditions := {}
		if not _read_rows(placement.get("when", {}), conditions):
			return false
		row["when"] = conditions
		row["section_id"] = section.id
		row["section_kind"] = section.kind
		if section.kind == "main":
			view.main[row.node_id] = true
		slot_ids[row.slot_id] = true
		nodes[row.node_id] = row
		view.placements.append(row)
		# A node may appear in more than one section. The expanded view
		# always locates the first occurrence in the original display order.
		view.first_slot.get_or_add(row.node_id, row.slot_id)
		_collect_conditions(view.conditions, conditions)
	for edge: Variant in section.edges:
		if not edge is Dictionary or not nodes.has(edge.get("from")) or not nodes.has(edge.get("to")) \
				or edge.from == edge.to:
			return false
		var conditions := {}
		if not _read_rows(edge.get("when", {}), conditions):
			return false
		var gate: Variant = edge.get("gate", {})
		if not gate is Dictionary or (not gate.is_empty() and not _valid_gate(gate)):
			return false
		if gate.has("score") and not _valid_score(gate.score):
			return false
		var evidence: Variant = edge.get("edge_ids", [])
		var source_edge: bool = evidence is Array and not evidence.is_empty() and evidence.all(_nonempty)
		_collect_conditions(view.conditions, conditions)
		view.edges.append({"from": nodes[edge.from], "to": nodes[edge.to], "when": conditions, "gate": gate,
			"story_edge": section.kind == "extra" and source_edge})
	return true


static func _valid_route_targets(views: Dictionary) -> bool:
	for view: Dictionary in views.values():
		for placement: Dictionary in view.placements:
			var targets: Variant = placement.get("route_targets", [])
			if not targets is Array:
				return false
			for target: Variant in targets:
				if not target is Dictionary or not views.has(target.get("view")) \
						or not views[target.view].first_slot.has(target.get("node_id")):
					return false
	return true


static func _read_rows(raw: Variant, rows: Dictionary) -> bool:
	if not raw is Dictionary:
		return false
	for menu: Variant in raw:
		if not _nonempty(menu) or not "@" in menu:
			return false
		var value: Variant = raw[menu]
		var options: Array = [value] if value is String else value if value is Array else []
		if options.is_empty() or not options.all(_is_choice_row):
			return false
		rows[menu] = options.duplicate()
	return true


static func _is_choice_row(row: Variant) -> bool:
	if not row is String or not row.begins_with("row-"):
		return false
	var ordinal: String = row.trim_prefix("row-")
	return ordinal.is_valid_int() and int(ordinal) >= 0


static func _collect_conditions(combined: Dictionary, conditions: Dictionary) -> void:
	for menu: String in conditions:
		var rows: Dictionary = combined.get_or_add(menu, {})
		for row: String in conditions[menu]:
			rows[row] = true


func _resolve_slot(page: String, placement: Dictionary, history: RefCounted, catalog_slot: Callable) -> Dictionary:
	var id: String = placement.node_id
	var slot: Dictionary = catalog_slot.call(id) if catalog_slot.is_valid() else history.route_slot(id)
	if page == itinerary.get("hero", "") and id == itinerary.get("entry", "") and placement.section_kind == "main":
		# Exactly one source-checked start may be offered in personal mode.
		# Keep real read status. It is not a free chapter catalog entitlement.
		if slot.locked:
			slot["node_id"] = id
			slot["title"] = history._chapter_directory.title(id)
			slot["preview_read"] = false
			slot["locked"] = false
		slot["planned_entry"] = true
		slot["can_jump"] = true
	return slot


func project_view(page: String, history: RefCounted, proof: RefCounted,
		catalog_slot := Callable(), show_all := false) -> Dictionary:
	if not _views.has(page):
		return {}
	var cleared := catalog_slot.is_valid()
	var view: Dictionary = _views[page]
	var decisions := _decisions(page, view, proof)
	var main := _main_route(page, view, decisions)
	var unresolved := _unresolved_menus(page, view, decisions, proof)
	var result := {"id": page, "sections": view.sections.duplicate(true), "placements": [], "links": [],
		"frontier_slot_ids": [], "frontier_links": [], "cross_links": [], "primary_column": view.primary_column}
	var slots := {}
	var shown_nodes := {}
	var states: Dictionary = proof.node_states()
	if not itinerary.is_empty():
		MapRoute.mark_branches(states,proof,itinerary.rows)
	for placement: Dictionary in view.placements:
		if not show_all and not _shows_placement(page, placement, decisions, main):
			continue
		var pending_branch := not show_all and _requires_unresolved_row(placement, unresolved)
		var locating: bool = pending_branch and placement.slot_id == _located.get(page, "")
		if pending_branch and not locating:
			continue
		var id: String = placement.node_id
		var slot := _resolve_slot(page, placement, history, catalog_slot)
		if locating:
			if slot.locked:
				continue
			result.sections.append(LOCATED_SECTION.duplicate())
		var menus: Dictionary = proof.menus_for_node(id)
		slot.merge({"slot_id": placement.slot_id, "column": int(placement.column), "row": int(placement.row),
			"section_id": LOCATED_SECTION.id if locating else placement.section_id, "has_choice": not menus.is_empty()})
		if placement.has("number"):
			slot["number"] = placement.number
		if placement.get("ending") == true:
			slot["ending"] = true
		var ending: Variant = placement.get("conditional_ending")
		if _valid_gate(ending):
			slot["conditional_ending"] = {"id": ending.id, "label": ending.label}
		if not slot.locked:
			if _chapter_stickers.has(id):
				slot["chapter_sticker"] = _chapter_stickers[id]
			if _entry_nodes.get(page) == id:
				slot["personal_entry"] = true
			var options := _options(page, view, menus, proof, cleared)
			slot["has_choice"] = not options.is_empty()
			if not options.is_empty():
				slot["choice_options"] = options
				slot["is_branch"] = true
			if states.has(id):
				slot["choice_state"] = states[id]
			var targets := []
			for target: Dictionary in placement.get("route_targets", []):
				_add_route_target(targets, target.view, target.node_id, proof, show_all)
			var departures: Dictionary = main.get("departures", {}).get(id, {})
			for target: String in departures:
				for route: String in _reachability.departure_routes(departures[target]):
					_add_route_target(targets, route, target, proof, show_all)
			if not departures.is_empty():
				slot["route_departure"] = true
			if not targets.is_empty():
				slot["route_targets"] = targets
		if slot.has_choice and menus.keys().any(func(menu: String) -> bool: return unresolved.has(menu)):
			slot["unresolved_choice"] = true
		slots[placement.slot_id] = slot
		shown_nodes[id] = true
		result.placements.append(slot)
	var pairs: Dictionary = history.route_traversal_index()
	var frontier := {}
	var lines := {}
	var drafts: Dictionary = _overrides.get(page, {})
	var catalog_links: Array[Dictionary] = []
	for edge: Dictionary in view.edges:
		var from: Dictionary = slots.get(edge.from.slot_id, {})
		var to: Dictionary = slots.get(edge.to.slot_id, {})
		var follows_route := _shows_edge(page, edge, decisions, main)
		if (from.is_empty() or to.is_empty() or from.section_id != to.section_id
				or (not show_all and not follows_route)):
			continue
		var destinations: Dictionary = lines.get_or_add(from.slot_id, {})
		if destinations.has(to.slot_id):
			continue
		destinations[to.slot_id] = true
		var conditions: Dictionary = edge.to.when if not edge.to.when.is_empty() else edge.from.when
		var link := {"from_slot": from.slot_id, "to_slot": to.slot_id}
		var terms: Dictionary = edge.when if not edge.when.is_empty() else conditions
		var state := _link_state(terms, decisions)
		if not drafts.is_empty():
			for term: String in terms:
				if not str(drafts.get(term, "")).is_empty():
					link["trial"] = state == "selected"
					break
		if not edge.gate.is_empty():
			link["conditional"] = true
			link["gate"] = {"id": edge.gate.id, "label": edge.gate.label}
			if edge.gate.has("score"):
				link["condition_state"] = _score_state(page, edge.gate.score, proof)
		elif state != "unselected":
			link["active"] = state == "selected"
		link["traversed"] = pairs.get(edge.from.node_id, {}).has(edge.to.node_id)
		if (from.get("preview_read", false) and to.get("preview_read", false) and link.traversed) \
				or (not cleared and link.has("active") and not from.locked and not to.locked):
			result.links.append(link)
		elif cleared:
			# The directory may depict source paths with no played traversal. In
			# the expanded view, a path excluded by graph choices stays neutral.
			if not follows_route:
				link.erase("active")
			catalog_links.append(link)
		elif not from.locked and to.locked:
			result.frontier_links.append(link)
			frontier[to.slot_id] = true
			if states.has(edge.to.node_id):
				to["choice_state"] = states[edge.to.node_id]
		elif page == "prelude" and edge.story_edge:
			# Extra story columns can show their source structure even when
			# neither endpoint has a usable traversal receipt.
			result.links.append(link)
	result.frontier_slot_ids = frontier.keys()
	if cleared:
		result["catalog_links"] = catalog_links
	if not _is_personal(page):
		_add_cross_links(result, page, shown_nodes, pairs, history, proof, show_all)
	return result


func _add_route_target(targets: Array, page: String, node: String, proof: RefCounted, show_all: bool) -> void:
	var target_slot := current_slot(page, node, proof, show_all)
	if not target_slot.is_empty() and not targets.any(func(target: Dictionary) -> bool: return target.slot_id == target_slot):
		targets.append({"view": page, "node_id": node, "slot_id": target_slot})


func _add_cross_links(result: Dictionary, page: String, shown_nodes: Dictionary, pairs: Dictionary,
		history: RefCounted, proof: RefCounted, show_all: bool) -> void:
	var visible_by_page := {}
	for slot: Dictionary in result.placements:
		if not slot.get("preview_read", false):
			continue
		for target: String in pairs.get(slot.node_id, {}):
			if shown_nodes.has(target) or not history.route_slot(target).get("preview_read", false):
				continue
			var canonical: String = history.route_canonical_page(target)
			var candidates: Array[String] = []
			if not canonical.is_empty() and canonical != page:
				candidates.append(canonical)
			for next: Dictionary in pages:
				if next.id != page and next.id != canonical:
					candidates.append(next.id)
			for next: String in candidates:
				if not visible_by_page.has(next):
					visible_by_page[next] = _visible_nodes(next, proof, show_all)
				var destination: String = visible_by_page[next].get(target, "")
				if not destination.is_empty():
					result.cross_links.append({"from_slot": slot.slot_id, "to_page": next,
						"to_node": target, "to_slot": destination, "traversed": true})
					break


func current_slot(page: String, node: String, proof: RefCounted, show_all := false) -> String:
	if page.is_empty() or node.is_empty() or not _views.has(page):
		return ""
	return _visible_nodes(page, proof, show_all).get(node, "")


func contains_chapter(page: String, node: String) -> bool:
	return _views.has(page) and _views[page].first_slot.has(node)


func locate_chapter(page: String, node: String, proof: RefCounted) -> String:
	var visible := current_slot(page, node, proof)
	if not visible.is_empty():
		return visible
	var view: Dictionary = _views.get(page, {})
	var unresolved := _locate_unresolved(page, node, view, proof)
	if not unresolved.is_empty():
		return unresolved
	if _uses_main_route(page) and view.get("main", {}).has(node):
		_restore_visible_main_chapter(page, node, view, proof)
		var restored := current_slot(page, node, proof)
		return restored if not restored.is_empty() else _locate_unresolved(page, node, view, proof)
	for placement: Dictionary in view.get("placements", []):
		if placement.node_id != node:
			continue
		var decisions := _decisions(page, view, proof)
		var overrides: Dictionary = _overrides.get_or_add(page, {})
		for menu: String in placement.when:
			if not decisions.has(menu) or decisions[menu] in placement.when[menu]:
				continue
			overrides.erase(menu)
			var actual: String = proof.selected_row(menu)
			if not actual.is_empty() and _allowed(page, view, menu, actual) and actual not in placement.when[menu]:
				# The current bookmark can predate other actual choices in global history.
				# Show the unresolved earlier route without claiming it proves a choice.
				overrides[menu] = ""
		var restored := current_slot(page, node, proof)
		return restored if not restored.is_empty() else _locate_unresolved(page, node, view, proof)
	return ""


func _locate_unresolved(page: String, node: String, view: Dictionary, proof: RefCounted) -> String:
	if not _is_personal(page) or view.is_empty():
		return ""
	var decisions := _decisions(page, view, proof)
	var main := _main_route(page, view, decisions)
	var unresolved := _unresolved_menus(page, view, decisions, proof)
	for placement: Dictionary in view.placements:
		if (placement.node_id == node and _shows_placement(page, placement, decisions, main)
				and _requires_unresolved_row(placement, unresolved)):
			_located[page] = placement.slot_id
			return placement.slot_id
	return ""


func _restore_visible_main_chapter(page: String, node: String, view: Dictionary, proof: RefCounted) -> void:
	var original := _decisions(page, view, proof)
	var decisions := original.duplicate()
	var overrides: Dictionary = _overrides.get_or_add(page, {})
	var menus: Array = overrides.keys()
	for menu: String in original:
		if not overrides.has(menu):
			menus.append(menu)
	var reduced: Array[String] = []
	for menu: String in menus:
		if not original.has(menu) or not _reachability.menus.has(menu):
			continue
		reduced.append(menu)
		var actual: String = proof.selected_row(menu)
		# First remove the alternate selection and test the earned original choice.
		if not actual.is_empty() and actual != decisions[menu]:
			decisions[menu] = actual
			if _main_route(page, view, decisions).nodes.has(node):
				break
		decisions.erase(menu)
		if _main_route(page, view, decisions).nodes.has(node):
			break
	if not _main_route(page, view, decisions).nodes.has(node):
		return
	# Reapply every compatible display choice and change only this page.
	for menu: String in reduced:
		var current: String = decisions.get(menu, "")
		decisions[menu] = original[menu]
		if not _main_route(page, view, decisions).nodes.has(node):
			_replace_decision(decisions, menu, current)
		var selected: String = decisions.get(menu, "")
		if selected == original[menu]:
			# Even a draft matching the earned row is a separate preview marker.
			continue
		if selected == proof.selected_row(menu):
			overrides.erase(menu)
		else:
			overrides[menu] = selected


static func _replace_decision(decisions: Dictionary, menu: String, row: String) -> void:
	if row.is_empty():
		decisions.erase(menu)
	else:
		decisions[menu] = row


func _visible_nodes(page: String, proof: RefCounted, show_all: bool) -> Dictionary:
	var view: Dictionary = _views[page]
	if show_all:
		return view.first_slot
	var decisions := _decisions(page, view, proof)
	var main := _main_route(page, view, decisions)
	var unresolved := _unresolved_menus(page, view, decisions, proof)
	var visible := {}
	for placement: Dictionary in view.placements:
		if _shows_placement(page, placement, decisions, main) \
				and (placement.slot_id == _located.get(page, "") or not _requires_unresolved_row(placement, unresolved)):
			if not visible.has(placement.node_id):
				visible[placement.node_id] = placement.slot_id
	return visible


func select_choice(page: String, slot_id: String, menu: String, id: String,
		history: RefCounted, proof: RefCounted, catalog_slot := Callable(), show_all := false,
		age_locked := Callable()) -> bool:
	if not _views.has(page):
		return false
	var view: Dictionary = _views[page]
	# The expanded chart contains every placement. Recheck this card against
	# live progress and source options, never trust a previously drawn button.
	# A filtered chart must additionally prove the card is still visible.
	var cards: Array = view.placements if show_all else project_view(page, history, proof, catalog_slot).placements
	for card: Dictionary in cards:
		if card.slot_id != slot_id:
			continue
		var slot := _resolve_slot(page, card, history, catalog_slot) if show_all else card
		if slot.locked or (age_locked.is_valid() and age_locked.call(slot)):
			return false
		var options: Array = (_options(page, view, proof.menus_for_node(card.node_id), proof, catalog_slot.is_valid())
			if show_all else slot.get("choice_options", []))
		for option: Dictionary in options:
			if option.menu_id == menu and option.id == id and option.enabled and not option.trial:
				_overrides.get_or_add(page, {})[menu] = id
				_located.erase(page)
				return true
		break
	return false


func undo_trials(page: String, slot_id: String, proof: RefCounted) -> void:
	for card: Dictionary in _views.get(page, {}).get("placements", []):
		if card.slot_id == slot_id:
			for menu: String in proof.menus_for_node(card.node_id):
				_overrides.get(page, {}).erase(menu)
			return


func clear_choice(menu: String) -> void:
	for page: Dictionary in _overrides.values():
		page.erase(menu)


func clear_located_chapter() -> void:
	_located.clear()


func reset_choices() -> void:
	_overrides.clear()
	clear_located_chapter()


func _options(page: String, view: Dictionary, menus: Dictionary, proof: RefCounted, cleared: bool) -> Array:
	var options := []
	for menu: String in menus:
		var admitted: bool = proof.can_inspect_menu(menu)
		var planned:String=itinerary.get("rows",{}).get(menu,"")
		if not admitted and not cleared and planned.is_empty():
			continue
		var current := _selected(page, menu, proof)
		for row: Dictionary in menus[menu]:
			var enabled: bool = admitted and row.get("enabled", false) and _allowed(page, view, menu, row.id)
			if row.get("requires_context", false) and not proof.was_offered(menu, row.id):
				enabled = false
			options.append({"menu_id": menu, "id": row.id, "text": Takashi.choice(menu, row), "enabled": enabled,
				"mapped":planned==row.id, "selected": current == row.id, "visited": proof.was_chosen(menu, row.id),
				"trial": _overrides.get(page, {}).get(menu) == row.id,
				"display_target": row.get("display_target", "")})
	return options


func _decisions(page: String, view: Dictionary, proof: RefCounted) -> Dictionary:
	var decisions := {}
	var menu_ids: Array = view.conditions.keys()
	if _uses_main_route(page):
		for menu: String in _reachability.menus:
			if not view.conditions.has(menu):
				menu_ids.append(menu)
	for menu: String in menu_ids:
		var row := _selected(page, menu, proof)
		if not row.is_empty() and _allowed(page, view, menu, row):
			decisions[menu] = row
	return decisions


func _selected(page: String, menu: String, proof: RefCounted) -> String:
	var manual: Dictionary=_overrides.get(page,{})
	if manual.has(menu):return manual[menu]
	var plan: Dictionary=itinerary.get("rows",{})
	if plan.has(menu):return plan[menu]
	return proof.selected_row(menu)


func _allowed(page: String, view: Dictionary, menu: String, row: String) -> bool:
	return not _is_personal(page) or (_uses_main_route(page) and _reachability.menus.has(menu)) \
		or not view.allowed.has(menu) or view.allowed[menu].has(row)


static func _is_personal(page: String) -> bool:
	return page not in ["common", "prelude"]


func _uses_main_route(page: String) -> bool:
	return _reachability != null and _is_personal(page)


func _main_route(page: String, view: Dictionary, decisions: Dictionary) -> Dictionary:
	return _reachability.project(page, view.main, decisions) if _uses_main_route(page) else {}


static func _unresolved_menus(page: String, view: Dictionary, decisions: Dictionary, proof: RefCounted) -> Dictionary:
	var unresolved := {}
	if _is_personal(page):
		for menu: String in view.conditions:
			if decisions.has(menu):
				continue
			var candidates: Array = proof.selectable_source_rows(menu)
			if candidates.size() >= 2:
				unresolved[menu] = candidates
	return unresolved


static func _requires_unresolved_row(placement: Dictionary, unresolved: Dictionary) -> bool:
	for menu: String in placement.when:
		if unresolved.has(menu) and unresolved[menu].any(
				func(row: String) -> bool: return not placement.when[menu].has(row)):
			return true
	return false


static func _shows_placement(page: String, placement: Dictionary, decisions: Dictionary, main: Dictionary) -> bool:
	if placement.section_kind == "main" and not main.is_empty():
		return main.nodes.has(placement.node_id)
	return not _is_personal(page) or _matches(placement.when, decisions)


static func _shows_edge(page: String, edge: Dictionary, decisions: Dictionary, main: Dictionary) -> bool:
	if edge.from.section_kind == "main" and not main.is_empty():
		return main.pairs.get(edge.from.node_id, {}).has(edge.to.node_id)
	return not _is_personal(page) or _matches(edge.when, decisions)


static func _matches(conditions: Dictionary, decisions: Dictionary) -> bool:
	for menu: String in conditions:
		if decisions.has(menu) and not conditions[menu].has(decisions[menu]):
			return false
	return true


static func _link_state(conditions: Dictionary, decisions: Dictionary) -> String:
	if not _matches(conditions, decisions):
		return "not_selected"
	if not conditions.is_empty() and conditions.keys().all(func(menu: String) -> bool: return decisions.has(menu)):
		return "selected"
	return "unselected"


static func _nonempty(value: Variant) -> bool:
	return value is String and not value.is_empty()


static func _valid_gate(gate: Variant) -> bool:
	return gate is Dictionary and _nonempty(gate.get("id")) and _nonempty(gate.get("label"))


static func _valid_score(score: Variant) -> bool:
	if (not score is Dictionary or not _grid_index(score.get("initial"))
			or not _grid_index(score.get("threshold")) or not score.get("pass") is bool
			or not score.get("terms") is Array or score.terms.is_empty()):
		return false
	var menus := {}
	for term: Variant in score.terms:
		if (not term is Dictionary or not _nonempty(term.get("menu")) or menus.has(term.menu)
				or not term.get("deltas") is Array or term.deltas.is_empty()
				or not term.deltas.all(func(delta: Variant) -> bool: return _grid_index(delta) and int(delta) <= 1)):
			return false
		menus[term.menu] = true
	return true


func _score_state(page: String, score: Dictionary, proof: RefCounted) -> String:
	var scopes: Array = score.terms.map(func(term: Dictionary) -> String: return term.menu)
	var epoch: String = proof.latest_scope(scopes)
	var choices: Dictionary = _overrides.get(page, {})
	var low := int(score.initial)
	var high := low
	for term: Dictionary in score.terms:
		var row: String = choices.get(term.menu, proof.scoped_selected_row(term.menu, epoch))
		var index := int(row.trim_prefix("row-")) if not row.is_empty() else -1
		if index >= 0 and index < term.deltas.size():
			low += int(term.deltas[index])
			high += int(term.deltas[index])
		else:
			low += int(term.deltas.min())
			high += int(term.deltas.max())
	if low < score.threshold and high >= score.threshold:
		return "unknown"
	return "satisfied" if (low >= score.threshold) == score["pass"] else "excluded"


static func _grid_index(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(value) and value == int(value) and value >= 0 and value <= 100000
