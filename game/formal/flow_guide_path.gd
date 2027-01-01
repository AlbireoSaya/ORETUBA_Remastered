extends RefCounted
## The map can project choices without loading the story interpreter.
## The confirmed start uses this same path, then executes every step.
const R_MENU := "OTR:s03c_01d.tob@host-otr.ai_choice_01d"
const UNREACHABLE := 0x7fffffffffffffff


static func project_choices(atlas, guide, hero: String, flags: Dictionary, previous: Dictionary) -> Dictionary:
	var failure := {"ok": false, "message": "这条路线在当前进度下不可用。"}
	if atlas == null or guide == null or not guide.matches_model(atlas._reachability):
		return failure
	var root: int = guide._root(flags)
	var goal: String = atlas._entry_nodes.get(hero, "")
	if root < 0 or goal.is_empty():
		return failure
	var path := _solve(atlas._reachability, guide, root, hero, goal, previous)
	if path.is_empty() or path[-1].to != goal:
		return failure
	var choices := {}
	for edge: Dictionary in path:
		if edge.menu == "":
			continue
		if choices.has(edge.menu):
			return failure
		choices[edge.menu] = edge.row
	return {"ok": true, "hero": hero, "id": goal, "choices": choices, "steps": path.size()}


# First maximize the number of menus, then prefer the existing choices,
# then minimize transitions. Keep the first arc on ties. The destination
# index always decreases, so a single forward pass suffices.
static func _solve(graph, guide, root: int, hero: String, goal: String, previous: Dictionary) -> Array:
	var route: int = graph._routes.find(hero)
	var target: int = graph._chapters.find(goal)
	if route < 0 or target < 0 or root < 0 or root >= graph._states.size():
		return []
	var bit := 1 << route
	var states: Array = graph._states
	var menus: Array = graph.menus
	var endings: PackedInt32Array = guide._endings
	var menu_reward := (menus.size() + 1) * states.size()
	var cost := PackedInt64Array()
	cost.resize(root + 1)
	cost.fill(UNREACHABLE)
	var chosen := PackedInt32Array()
	chosen.resize(root + 1)
	chosen.fill(-1)
	for i in root + 1:
		if (endings[i] & bit) == 0:
			continue
		var record: Array = states[i]
		if int(record[0]) == target:
			cost[i] = 0
			continue
		var arcs: Array = record[2]
		for index in arcs.size():
			var arc: Array = arcs[index]
			var j := int(arc[0])
			if cost[j] == UNREACHABLE:
				continue
			var score := cost[j] + 1
			if arc[1] >= 0:
				var menu: String = menus[int(arc[1])]
				if menu == R_MENU and hero != "ai":
					continue
				score -= menu_reward
				if previous.has(menu) and previous[menu] != "row-%d" % int(arc[2]):
					score += states.size()
			if score < cost[i]:
				cost[i] = score
				chosen[i] = index
	# Allocate edge records only for the selected route.
	var path := []
	while chosen[root] >= 0:
		var record: Array = states[root]
		var arc: Array = record[2][chosen[root]]
		var j := int(arc[0])
		var menu: String = menus[int(arc[1])] if arc[1] >= 0 else ""
		var row := "row-%d" % int(arc[2]) if arc[1] >= 0 else ""
		path.append({"from": graph._chapters[int(record[0])], "to": graph._chapters[int(states[j][0])],
			"next": j, "menu": menu, "row": row})
		root = j
	return path
