extends RefCounted
## Campaign chapter stickers are specific to the chapter's original identity.

const PERSONAL_ROUTES := ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]


static func from_atlas(views: Array) -> Dictionary:
	var stickers := {}
	var main_sections := {}
	var memberships := {}
	for view: Dictionary in views:
		for section: Dictionary in view.sections:
			var personal: bool = view.id in PERSONAL_ROUTES and section.kind == "main"
			if personal:
				if main_sections.has(view.id):
					return {}
				main_sections[view.id] = section
			for card: Dictionary in section.nodes:
				var node: String = card.node_id
				if node.begins_with("OT:"):
					stickers[node] = "common"
				if personal:
					memberships.get_or_add(node, {})[view.id] = true
	if main_sections.size() != PERSONAL_ROUTES.size():
		return {}
	for route: String in PERSONAL_ROUTES:
		var section: Dictionary = main_sections[route]
		var entry: Variant = section.get("route_entry_node", "")
		if not entry is String or not memberships.get(entry, {}).has(route):
			return {}
		# The route may display exclusive approaches to the original entry (including a failed gate).
		# Only chapters reached from that entry over original edges can have a personal sticker.
		var reached := _after_entry(entry, section.edges)
		if reached.is_empty():
			return {}
		for node: String in reached:
			if memberships[node].size() == 1 and node.get_slice(":", 0) in ["OT", "OTR", "OTV"]:
				stickers[node] = route
	return stickers


static func _after_entry(entry: String, edges: Array) -> Dictionary:
	if edges.is_empty():
		return {}
	var successors := {}
	for edge: Dictionary in edges:
		var evidence: Variant = edge.get("edge_ids", [])
		if not evidence is Array or evidence.is_empty() \
				or not evidence.all(func(id: Variant) -> bool: return id is String and not id.is_empty()):
			return {}
		successors.get_or_add(edge.from, []).append(edge.to)
	var seen := {}
	var pending: Array = [entry]
	while not pending.is_empty():
		var node: String = pending.pop_back()
		if not seen.has(node):
			seen[node] = true
			pending.append_array(successors.get(node, []))
	return seen
