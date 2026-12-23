extends RefCounted

# Layout uses the catalog privately. The page still exports the usual locked
# slots and exposes links only once the running game has traversed them.
static func arrange(raw_placements: Array, candidates: Array) -> Dictionary:
	var placements := raw_placements.duplicate()
	placements.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a["row"] < b["row"] or (a["row"] == b["row"] and a["column"] < b["column"])
	)
	var order: Array[String] = []
	var indices := {}
	var parents := {}
	var children := {}
	for placement: Dictionary in placements:
		var node_id: String = placement["node_id"]
		indices[node_id] = order.size()
		order.append(node_id)
		parents[node_id] = []
		children[node_id] = []

	var backward: Array[Array] = []
	for edge: Dictionary in candidates:
		var from_id: String = edge["from"]
		var to_id: Variant = edge.get("to")
		if from_id == to_id or not indices.has(from_id) or not indices.has(to_id):
			continue
		if indices[from_id] < indices[to_id]:
			_connect(from_id, to_id, parents, children)
		elif edge.get("kind") not in ["return", "parent_return"]:
			backward.append([from_id, to_id])
	# The original order prioritizes the through routes. A real reverse
	# connection can shape the layout when it does not close a cycle.
	for pair: Array in backward:
		if not _reaches(pair[1], pair[0], children):
			_connect(pair[0], pair[1], parents, children)
	for node_id: String in order:
		children[node_id].sort_custom(func(a: String, b: String) -> bool: return indices[a] < indices[b])

	var assigned := {}
	var first_row := 0
	for node_id: String in order:
		if assigned.has(node_id):
			continue
		var component := _component(node_id, parents, children)
		first_row = _place_component(component, order, parents, children, assigned, first_row)

	var minimum := 0
	for cell: Vector2i in assigned.values():
		minimum = mini(minimum, cell.x)
	var cells := {}
	for row: Dictionary in placements:
		var original := Vector2i(int(row["column"]), int(row["row"]))
		cells[original] = (assigned[row["node_id"]] as Vector2i) - Vector2i(minimum, 0)
	var primary_column: int = assigned[order[0]].x - minimum if not order.is_empty() else 0
	return {"cells": cells, "primary_column": primary_column}


static func _connect(from_id: String, to_id: String, parents: Dictionary, children: Dictionary) -> void:
	if not children[from_id].has(to_id):
		children[from_id].append(to_id)
		parents[to_id].append(from_id)


static func _reaches(source: String, target: String, children: Dictionary) -> bool:
	var pending: Array[String] = [source]
	var seen := {source: true}
	var index := 0
	while index < pending.size():
		var current := pending[index]
		if current == target:
			return true
		for child: String in children[current]:
			if not seen.has(child):
				seen[child] = true
				pending.append(child)
		index += 1
	return false


static func _component(start: String, parents: Dictionary, children: Dictionary) -> Dictionary:
	var seen := {start: true}
	var pending: Array[String] = [start]
	var index := 0
	while index < pending.size():
		var current := pending[index]
		for neighbor: String in parents[current] + children[current]:
			if not seen.has(neighbor):
				seen[neighbor] = true
				pending.append(neighbor)
		index += 1
	return seen


static func _place_component(component: Dictionary, order: Array[String], parents: Dictionary,
		children: Dictionary, assigned: Dictionary, first_row: int) -> int:
	var ready: Array[String] = []
	var indegrees := {}
	var ancestors := {}
	var occupied := {}
	var deepest := first_row
	for node_id: String in order:
		if not component.has(node_id):
			continue
		indegrees[node_id] = parents[node_id].size()
		if indegrees[node_id] == 0:
			ready.append(node_id)
	var index := 0
	while index < ready.size():
		var node_id := ready[index]
		var incoming: Array = parents[node_id]
		var row := first_row
		var lineage := {node_id: true}
		for parent_id: String in incoming:
			var place: Vector2i = assigned[parent_id]
			row = maxi(row, place.y + 1)
			lineage.merge(ancestors[parent_id])
		ancestors[node_id] = lineage
		var lane := _want_lane(node_id, incoming, children, ancestors, assigned)
		if not occupied.has(row):
			occupied[row] = {}
		var used: Dictionary = occupied[row]
		var column := _vacant_lane(lane, used)
		used[column] = true
		assigned[node_id] = Vector2i(column, row)
		deepest = maxi(deepest, row)
		for child: String in children[node_id]:
			indegrees[child] -= 1
			if indegrees[child] == 0:
				ready.append(child)
		index += 1
	return deepest + 2


static func _want_lane(node_id: String, incoming: Array, children: Dictionary, ancestors: Dictionary,
		assigned: Dictionary) -> int:
	if incoming.is_empty():
		return 0
	var first: Vector2i = assigned[incoming[0]]
	if incoming.size() == 1:
		var siblings: Array = children[incoming[0]]
		var middle := floori(siblings.size() * 0.5)
		var offset := siblings.find(node_id) - middle
		if siblings.size() % 2 == 0 and offset >= 0:
			offset += 1
		return first.x + offset
	# Rejoin on the most recent ancestor that all incoming branches share.
	var common: Dictionary = ancestors[incoming[0]]
	var latest := -1
	var chosen := 0
	for ancestor: String in common:
		var cell: Vector2i = assigned[ancestor]
		if cell.y <= latest:
			continue
		if incoming.all(func(parent_id: String) -> bool: return ancestors[parent_id].has(ancestor)):
			latest = cell.y
			chosen = cell.x
	if latest >= 0:
		return chosen
	var lanes := 0
	for parent_id: String in incoming:
		lanes += assigned[parent_id].x
	return roundi(float(lanes) / incoming.size())


static func _vacant_lane(preferred: int, used: Dictionary) -> int:
	var distance := 0
	while used.has(preferred - distance) and used.has(preferred + distance):
		distance += 1
	return preferred + distance if used.has(preferred - distance) else preferred - distance
