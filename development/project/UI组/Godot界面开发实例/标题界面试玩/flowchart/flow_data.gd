extends RefCounted
## Local UI demonstration. The formal player supplies its own live projection.

const DATA := "res://flowchart/data/demo_projection-r27.json"
const FIRST_PAGE := "prelude"

var _catalog: Array[Dictionary] = []
var _pages := {}
var _places := {}
var _entry_titles := {}
var _visited_titles := {}
var _incoming := {}
var _choice_states := {}
var _traveled_pairs: Array[Array] = []
var _current_node := ""


func _init(include_sample_progress := true) -> void:
	var payload: Variant = JSON.parse_string(FileAccess.get_file_as_string(DATA))
	if not payload is Dictionary or payload.get("schema") != "wingless-ui-demo-projection/1":
		push_error("Cannot load the nine-page demo projection")
		return
	for page: Dictionary in payload.pages:
		var page_id: String = page.id
		_catalog.append({"id": page_id, "label": page.label})
		_pages[page_id] = page
		for index in page.cells.size():
			var node_id: String = page.cells[index][0]
			_places[node_id] = {"page": page_id, "slot": "%s-%03d" % [page_id, index]}
	_entry_titles = payload.entry_titles
	for pair: Array in payload.forward_pairs:
		_incoming.get_or_add(pair[1], []).append(pair[0])
	if include_sample_progress:
		_visited_titles = payload.sample_titles
		_choice_states = payload.sample_choice_states
		_current_node = payload.current_node
		_load_sample_traversal(payload.sample_paths)


func page_catalog() -> Array[Dictionary]:
	return _catalog.duplicate(true)


func current_page_id() -> String:
	return _places.get(_current_node, {}).get("page", FIRST_PAGE)


func current_slot_id(page_id: String) -> String:
	var place: Dictionary = _places.get(_current_node, {})
	return place.get("slot", "") if place.get("page") == page_id else ""


func project_view(page_id: String) -> Dictionary:
	if not _pages.has(page_id):
		return {}

	var page: Dictionary = _pages[page_id]
	var placements: Array[Dictionary] = []
	var links: Array[Dictionary] = []
	var cross_links: Array[Dictionary] = []
	var frontier: Array[String] = []
	var frontier_links: Array[Dictionary] = []
	var outgoing := {}
	for pair: Array in _traveled_pairs:
		var from_node: String = pair[0]
		var to_node: String = pair[1]
		var from: Dictionary = _places[from_node]
		var target: Dictionary = _places[to_node]
		if from.page != page_id:
			continue
		outgoing[from_node] = int(outgoing.get(from_node, 0)) + 1
		if target.page == page_id:
			links.append({"from_slot": from.slot, "to_slot": target.slot, "traversed": true})
		else:
			cross_links.append({"from_slot": from.slot, "to_page": target.page, "to_node": to_node})

	for cell: Array in page.cells:
		var node_id: String = cell[0]
		var visited := _visited_titles.has(node_id)
		var entry := _entry_titles.has(node_id)
		var slot := {
			"slot_id": _places[node_id].slot,
			"column": int(cell[1]),
			"row": int(cell[2]),
			"locked": not visited and not entry,
		}
		if visited or entry:
			slot.merge({
				"node_id": node_id,
				"title": _visited_titles.get(node_id, _entry_titles.get(node_id, "")),
				"visited": visited,
				"current": node_id == _current_node,
				"is_entry": entry,
				"is_branch": int(outgoing.get(node_id, 0)) > 1,
				"can_jump": visited,
				"can_enter": entry,
			})
		else:
			var adjacent := false
			for source: String in _incoming.get(node_id, []):
				if not _visited_titles.has(source) and not _entry_titles.has(source):
					continue
				adjacent = true
				var place: Dictionary = _places[source]
				if place.page == page_id:
					frontier_links.append({"from_slot": place.slot, "to_slot": slot.slot_id})
			if adjacent:
				frontier.append(slot.slot_id)
		if _choice_states.has(node_id):
			slot["choice_state"] = _choice_states[node_id]
		placements.append(slot)

	return {
		"id": page_id,
		"label": page.label,
		"placements": placements,
		"links": links,
		"cross_links": cross_links,
		"frontier_slot_ids": frontier,
		"frontier_links": frontier_links,
		"primary_column": int(page.primary_column),
	}


func _load_sample_traversal(paths: Array) -> void:
	var seen_pairs := {}
	for sample: Array in paths:
		for index in range(1, sample.size()):
			var pair := [sample[index - 1], sample[index]]
			var key := JSON.stringify(pair)
			if not seen_pairs.has(key):
				seen_pairs[key] = true
				_traveled_pairs.append(pair)
