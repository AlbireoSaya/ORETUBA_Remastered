extends RefCounted
## Main-story states retain original control flags until their outgoing behavior is equivalent.

var menus: Array = []
var _chapters: Array = []
var _routes: Array = []
var _states: Array = []
var _roots: Array = []
var _alternate_masks := {}
var _cache := {}
var _mask_choices := PackedInt32Array()
var _masks := PackedInt32Array()
var _linear := PackedInt32Array()
var _origins: Array[Dictionary] = []


func configure(data: Variant, known_chapters: Dictionary, routes: Array) -> bool:
	if not data is Dictionary or not _valid_names(data.get("chapters"), known_chapters.keys()) \
			or not data.get("menus") is Array or not _valid_names(data.menus, data.menus) \
			or not _valid_names(data.get("routes"), routes) or data.routes.size() != routes.size() \
			or not data.get("states") is Array or data.states.is_empty() or not data.get("roots") is Array \
			or data.roots.is_empty():
		return false
	var maximum_mask := (1 << routes.size()) - 1
	for index: int in data.states.size():
		var state: Variant = data.states[index]
		if (not state is Array or state.size() != 3 or not _in_range(state[0], 0, data.chapters.size() - 1)
				or not _in_range(state[1], 0, maximum_mask) or not state[2] is Array):
			return false
		for edge: Variant in state[2]:
			if (not edge is Array or edge.size() != 3 or not _in_range(edge[0], 0, index - 1)
					or not _in_range(edge[1], -1, data.menus.size() - 1)
					or not _in_range(edge[2], -1, 1000) or (edge[1] == -1) != (edge[2] == -1)):
				return false
	if not data.roots.all(func(root: Variant) -> bool: return _in_range(root, 0, data.states.size() - 1)):
		return false
	var alternates: Variant = data.get("alternate_endings", {})
	if not alternates is Dictionary:
		return false
	var masks := {}
	for route: Variant in alternates:
		var bit: int = data.routes.find(route)
		if bit < 0 or not _valid_names(alternates[route], data.chapters):
			return false
		for chapter: String in alternates[route]:
			var chapter_index: int = data.chapters.find(chapter)
			if not data.states.any(func(state: Array) -> bool: return int(state[0]) == chapter_index and state[2].is_empty()):
				return false
			masks[chapter_index] = int(masks.get(chapter_index, 0)) | (1 << (routes.size() + bit))
	menus = data.menus
	_chapters = data.chapters
	_routes = data.routes
	_states = data.states
	_roots = data.roots
	_alternate_masks = masks
	# A state with one unconditional edge and no ending has exactly its
	# successor's reachable endings. Keep chapter boundaries for projections.
	_linear.resize(_states.size())
	_linear.fill(-1)
	for index: int in _states.size():
		var state: Array = _states[index]
		var edges: Array = state[2]
		if state[1] == 0 and edges.size() == 1 and edges[0][1] == -1:
			_linear[index] = int(edges[0][0])
	_origins.clear()
	for chapter: String in _chapters:
		var origin := {chapter: true}
		origin.make_read_only()
		_origins.append(origin)
	_cache.clear()
	_mask_choices.clear()
	_masks.clear()
	return true


func project(page: String, members: Dictionary, decisions: Dictionary) -> Dictionary:
	var cached: Dictionary = _cache.get(page, {})
	if cached.get("decisions") == decisions:
		return cached.projection
	var selected := PackedInt32Array()
	selected.resize(menus.size())
	for index: int in menus.size():
		var row: String = decisions.get(menus[index], "")
		selected[index] = int(row.trim_prefix("row-")) if not row.is_empty() else -1
	var masks := _terminal_masks(selected)
	var good := 1 << _routes.find(page)
	var desired := good | (good << _routes.size())
	var available := 0
	for state: Variant in _roots:
		available |= masks[int(state)]
	var keeps_route := (available & desired) != 0
	var projection := {"nodes": {}, "pairs": {}, "departures": {}, "has_ending": (available & good) != 0}
	# State IDs are dense reverse-topological indices. Most states have a
	# single predecessor, so pass its origin set through unchanged. Only a
	# join needs a new set, since sibling branches can share the old one.
	var arrivals := []
	arrivals.resize(_states.size())
	for state: Variant in _roots:
		if not keeps_route or (masks[int(state)] & desired) != 0:
			arrivals[int(state)] = {}
	for index: int in range(_states.size() - 1, -1, -1):
		if arrivals[index] == null:
			continue
		var state: Array = _states[index]
		var chapter := int(state[0])
		var name: String = _chapters[chapter]
		var origins: Dictionary = arrivals[index]
		arrivals[index] = null
		if members.has(name):
			projection.nodes[name] = true
			for previous: String in origins:
				if previous != name:
					projection.pairs.get_or_add(previous, {})[name] = true
			origins = _origins[chapter]
		elif not keeps_route and not origins.is_empty():
			for previous: String in origins:
				var departures: Dictionary = projection.departures.get_or_add(previous, {})
				departures[name] = int(departures.get(name, 0)) | masks[index]
			continue
		var next := _linear[index]
		if next >= 0:
			# An admitted linear state always admits its successor.
			if arrivals[next] == null:
				arrivals[next] = origins
			elif not origins.is_empty():
				arrivals[next] = arrivals[next].merged(origins)
			continue
		for edge: Array in state[2]:
			var destination := int(edge[0])
			if _permits(edge, selected) and (not keeps_route or (masks[destination] & desired) != 0):
				if arrivals[destination] == null:
					arrivals[destination] = origins
				elif not origins.is_empty():
					arrivals[destination] = arrivals[destination].merged(origins)
	_cache[page] = {"decisions": decisions.duplicate(), "projection": projection}
	return projection


func departure_routes(mask: int) -> Array[String]:
	var pages: Array[String] = []
	for index: int in _routes.size():
		if (mask & ((1 << index) | (1 << (_routes.size() + index)))) != 0:
			pages.append(_routes[index])
	return pages


func _terminal_masks(selected: PackedInt32Array) -> PackedInt32Array:
	# A choice set determines reachable endings across all pages. Keep
	# only the last result. Page-local overrides still change the key.
	if not _masks.is_empty() and selected == _mask_choices:
		return _masks
	var masks := PackedInt32Array()
	masks.resize(_states.size())
	for index: int in _states.size():
		var next := _linear[index]
		if next >= 0:
			masks[index] = masks[next]
			continue
		var state: Array = _states[index]
		var mask := int(state[1])
		if state[2].is_empty():
			mask |= int(_alternate_masks.get(int(state[0]), 0))
		for edge: Array in state[2]:
			if _permits(edge, selected):
				mask |= masks[int(edge[0])]
		masks[index] = mask
	_mask_choices = selected
	_masks = masks
	return masks


static func _permits(edge: Array, selected: PackedInt32Array) -> bool:
	var menu := int(edge[1])
	return menu < 0 or selected[menu] < 0 or selected[menu] == int(edge[2])


static func _valid_names(raw: Variant, known: Array) -> bool:
	if not raw is Array or raw.is_empty():
		return false
	var seen := {}
	for name: Variant in raw:
		if not name is String or name.is_empty() or seen.has(name) or not known.has(name):
			return false
		seen[name] = true
	return true


static func _in_range(value: Variant, minimum: int, maximum: int) -> bool:
	return (value is int or value is float) and is_finite(value) and value == int(value) \
		and value >= minimum and value <= maximum
