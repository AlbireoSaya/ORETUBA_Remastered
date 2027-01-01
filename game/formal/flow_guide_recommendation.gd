extends RefCounted
## Distinguishes required good-ending choices from source-proven, route-neutral detours.

const CONTEXT := "flow-guide-context-r01.json"
const SCHEMA := "wingless-flow-guide-context/1"
const HEX := "0123456789abcdef"
const Ledger := preload("res://fast/ledger.gd")
const Integrity := preload("res://fast/integrity.gd")

var _atlas_hash := ""
var _context_hash := ""
var _menus: Array = []
var _routes: Array = []
var _chapters: Array = []
var _roots: Array = []
var _states: Array = []
var _scores: Array = []
var _root_by_flags := {}
var _neutral_menus := {}
var _target_neutral := {}
var _chapter_states := {}
var _endings := PackedInt32Array()
var _last_key: Array = []
var _last_result := {}


func configure_path(atlas_path: String) -> bool:
	_atlas_hash = ""
	_context_hash = ""
	if not FileAccess.file_exists(atlas_path):
		return false
	var atlas := FileAccess.get_file_as_bytes(atlas_path)
	var context_path := atlas_path.get_base_dir().path_join(CONTEXT)
	if atlas.is_empty() or not FileAccess.file_exists(context_path):
		return false
	var source := FileAccess.get_file_as_bytes(context_path)
	if source.is_empty():
		return false
	var original: Variant = Ledger.from_bytes(atlas_path, atlas)
	var context: Variant = Ledger.from_bytes(context_path, source)
	var digest := Integrity.digest(atlas)
	if not (original is Dictionary and original.get("main_reachability") is Dictionary
			and context is Dictionary and not digest.is_empty() and context.get("atlas_sha256") == digest
			and configure(original.main_reachability, context)):
		return false
	_atlas_hash = digest
	_context_hash = Integrity.digest(source)
	return true


# A prepared graph can only be adopted for the files actually parsed.
func inputs_match(atlas_path: String) -> bool:
	return not _atlas_hash.is_empty() and not _context_hash.is_empty() \
		and Integrity.file(atlas_path) == _atlas_hash \
		and Integrity.file(atlas_path.get_base_dir().path_join(CONTEXT)) == _context_hash


func configure(graph: Dictionary, context: Dictionary = {}) -> bool:
	_atlas_hash = ""
	_context_hash = ""
	if (context.get("schema") != SCHEMA or not graph.get("chapters") is Array or not graph.get("states") is Array
			or not graph.get("menus") is Array or not graph.get("routes") is Array or graph.routes.size() != 7
			or not graph.get("roots") is Array or not context.get("root_states") is Dictionary
			or not context.get("scores") is Array or context.get("flag_order") != ["1", "2", "3", "681"]
			or context.get("chapter_count") != graph.chapters.size() or context.get("state_count") != graph.states.size()
			or context.scores.size() != graph.states.size()):
		return false
	if (not graph.chapters.all(func(name: Variant) -> bool: return name is String and not name.is_empty())
			or not graph.menus.all(func(name: Variant) -> bool: return name is String and not name.is_empty())):
		return false
	# The context and atlas may agree on an invalid index. Both the live
	# recommendation and the route preview index packed arrays by root.
	for root: Variant in graph.roots:
		if not _integer_in(root, 0, graph.states.size() - 1):
			return false
	for profile: Variant in context.root_states:
		if not profile is String or profile.length() != 4 or not graph.roots.has(context.root_states[profile]):
			return false
	var neutral: Variant = context.get("neutral_menus", [])
	if not neutral is Array:
		return false
	var proven := {}
	for menu: Variant in neutral:
		if not menu is String or not graph.menus.has(menu) or proven.has(menu):
			return false
		proven[menu] = true
	var endings := PackedInt32Array()
	endings.resize(graph.states.size())
	var chapters := {}
	var native_hosts := {}
	for index in graph.states.size():
		var row: Variant = graph.states[index]
		if (not row is Array or row.size() != 3 or not _integer_in(row[0], 0, graph.chapters.size() - 1)
				or not _integer_in(row[1], 0, 127) or not row[2] is Array or not context.scores[index] is Array):
			return false
		var chapter: String = graph.chapters[int(row[0])]
		chapters.get_or_add(chapter, {})[index] = true
		for arc: Variant in row[2]:
			if (not arc is Array or arc.size() != 3 or not _integer_in(arc[0], 0, index - 1)
					or not _integer_in(arc[1], -1, graph.menus.size() - 1) or not _integer_in(arc[2], -1, 32)
					or (arc[1] == -1) != (arc[2] == -1)):
				return false
			endings[index] |= endings[int(arc[0])]
			if int(arc[1]) >= 0:
				var menu: String = graph.menus[int(arc[1])]
				var origin := menu.get_slice("@", 0)
				if origin != chapter:
					var hosts: Dictionary = native_hosts.get_or_add(origin, {})
					hosts.get_or_add(chapter, {})[index] = true
		endings[index] |= int(row[1])
	# A native menu can be represented within another chapter's card. Only the
	# states actually offering that menu speak for the native runtime reference.
	for origin: String in native_hosts:
		var hosts: Dictionary = native_hosts[origin]
		if not chapters.has(origin) and hosts.size() == 1:
			chapters[origin] = hosts.values()[0]
	var target_neutral: Variant = context.get("target_neutral_states", {})
	if not target_neutral is Dictionary:
		return false
	var masks := {}
	for name: Variant in target_neutral:
		var menu: int = graph.menus.find(name)
		if menu < 0 or not target_neutral[name] is Dictionary:
			return false
		var by_state := {}
		for key: Variant in target_neutral[name]:
			if not key is String or not key.is_valid_int():
				return false
			var state: int = key.to_int()
			var mask: Variant = target_neutral[name][key]
			if (str(state) != key or not _integer_in(state, 0, graph.states.size() - 1)
					or not _integer_in(mask, 1, 127) or (int(mask) & endings[state]) != int(mask)
					or not graph.states[state][2].any(func(arc: Array) -> bool: return int(arc[1]) == menu)):
				return false
			by_state[state] = int(mask)
		masks[name] = by_state
	_chapter_states = chapters
	_chapters = graph.chapters
	_roots = graph.roots
	_menus = graph.menus
	_routes = graph.routes
	_states = graph.states
	_scores = context.scores
	_root_by_flags = context.root_states
	_neutral_menus = proven
	_target_neutral = masks
	_endings = endings
	_last_key.clear()
	_last_result.clear()
	return true


# The guide and atlas open separately. Equal numeric arcs are not enough
# if menu, chapter or route indices refer to different names.
func matches_model(model) -> bool:
	return model != null and model._routes == _routes and model.menus == _menus \
		and model._chapters == _chapters and model._roots == _roots and model._states == _states


func recommend(hero: String, decisions: Dictionary, current_node := "", opening_flags: Dictionary = {},
		played: Variant = null) -> Dictionary:
	var target := _routes.find(hero)
	var root := _root(opening_flags)
	if target < 0 or root < 0:
		return {}
	var score := _score(opening_flags)
	var candidates: Dictionary = _chapter_states.get(current_node, {})
	if candidates.is_empty() and not current_node.is_empty():
		return {}
	var prefix: Dictionary = played if played is Dictionary else decisions
	var key := [hero, decisions.duplicate(), current_node, score, root, prefix.duplicate()]
	if key == _last_key:
		return _last_result
	_last_key = key
	_last_result = {}
	var starts: Array[int] = [root]
	if not candidates.is_empty():
		starts = _live_states(root, candidates, score, _selection_rows(prefix))
	_last_result = _classify_choices(starts, _selection_rows(decisions), 1 << target)
	return _last_result


func _selection_rows(decisions: Dictionary) -> PackedInt32Array:
	var selected := PackedInt32Array()
	selected.resize(_menus.size())
	selected.fill(-1)
	for index in _menus.size():
		var row: Variant = decisions.get(_menus[index])
		if row is String and row.begins_with("row-") and row.substr(4).is_valid_int():
			selected[index] = row.substr(4).to_int()
	return selected


func _root(flags: Dictionary) -> int:
	var key := ""
	for name: String in ["1", "2", "3", "681"]:
		var value: Variant = flags.get(name)
		if value == null and name == "681" and key != "111":
			value = 0
		if not _integer_in(value, 0, 1):
			return -1
		key += str(int(value))
	return int(_root_by_flags.get(key, -1))


func _score(flags: Dictionary) -> String:
	var value := ""
	for index in range(791, 803):
		var word: Variant = flags.get(str(index))
		if not _integer_in(word, 0, 15):
			return ""
		value += HEX.substr(int(word), 1)
	return value


func _live_states(root: int, candidates: Dictionary, score: String, played: PackedInt32Array) -> Array[int]:
	var found: Array[int] = []
	var reached := _marks()
	reached[root] = 1
	for index in range(root, -1, -1):
		if not reached[index]:
			continue
		if candidates.has(index):
			if score.is_empty() or _scores[index].has(score):
				found.append(index)
			continue
		for arc: Array in _states[index][2]:
			if _permits(arc, played):
				reached[int(arc[0])] = 1
	return found


func _classify_choices(starts: Array[int], selected: PackedInt32Array, goal: int) -> Dictionary:
	var reached := _marks()
	for start in starts:
		if (_endings[start] & goal) == 0:
			return {}
		reached[start] = 1
	var by_menu := {}
	for index in range(_states.size() - 1, -1, -1):
		if not reached[index]:
			continue
		var offered := {}
		for arc: Array in _states[index][2]:
			var next := int(arc[0])
			var menu := int(arc[1])
			var reaches_goal := (_endings[next] & goal) != 0
			if menu >= 0:
				var rows: Dictionary = offered.get_or_add(menu, {"offered": 0, "winning": 0})
				var bit := 1 << int(arc[2])
				rows.offered |= bit
				if reaches_goal:
					rows.winning |= bit
			# Selection narrows the path to later menus, never the options that count as winning here.
			if reaches_goal and _permits(arc, selected):
				reached[next] = 1
		for menu: int in offered:
			var rows: Dictionary = offered[menu]
			var name: String = _menus[menu]
			var summary: Dictionary = by_menu.get_or_add(menu, {"winning": 0, "has_other": false, "unresolved": false, "neutral": true})
			summary.winning |= rows.winning
			summary.has_other = summary.has_other or (rows.offered & ~int(rows.winning)) != 0
			summary.unresolved = summary.unresolved or rows.winning == 0
			summary.neutral = summary.neutral and (_neutral_menus.has(name) \
				or (int(_target_neutral.get(name, {}).get(index, 0)) & goal) != 0)
	var result := {}
	for menu: int in by_menu:
		var summary: Dictionary = by_menu[menu]
		if summary.unresolved:
			continue
		var winning: int = summary.winning
		var name: String = _menus[menu]
		var kind := "neutral" if summary.neutral else ""
		if kind.is_empty() and summary.has_other and (winning & (winning - 1)) == 0:
			kind = "required"
		if not kind.is_empty():
			var rows := {}
			for row in 33:
				if (winning & (1 << row)) != 0:
					rows["row-%d" % row] = kind
			result[name] = rows
	return result


func _marks() -> PackedByteArray:
	var marks := PackedByteArray()
	marks.resize(_states.size())
	return marks


static func _permits(arc: Array, selected: PackedInt32Array) -> bool:
	var menu := int(arc[1])
	return menu < 0 or selected[menu] < 0 or selected[menu] == int(arc[2])


static func _integer_in(value: Variant, minimum: int, maximum: int) -> bool:
	return ((value is int or value is float) and is_finite(value) and value == int(value)
		and value >= minimum and value <= maximum)
