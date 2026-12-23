extends RefCounted
## The curated index is the only admission path for both typed and automatic
## navigation. Rendering code gets the original row, never a user-built path.

const FILE := "res://motion/catalog/index.json"
const TitleNames := preload("res://overlay.gd")
const Slot := preload("res://motion/actors/slot.gd")
# Only groups tied to a selected title have a supplied display title. Keep
# each group's real index key and variant for search and provenance.
const TITLE_GROUPS := [
	"asu21", "asu20", "miy01", "miy05", "hiy10", "hiy09", "nar25", "nar13",
	"ai_36", "ai_38", "kob28", "kob27", "mis76", "mis74", "tl2_bg1"
]
const FIELDS := {
	"portraits": ["actor", "outfit", "camera", "pose", "face"],
	"cg": ["actor", "group", "variant"]
}
const LABEL := {
	"actor": "人物", "outfit": "衣装", "camera": "景别", "pose": "姿势", "face": "表情",
	"group": "画组", "variant": "差分"
}
# Only the caption and search terms change for these five verified poses.
# Each source is identified by its asset digest or its composite recipe ID.
const POSE_TEXT := {
	"cit01e": ["双手抬至肩边", "叉腰点颊", {
		"portrait:cit01e": "04bf9ed45ce8013e017fdf9066115288c5f9c4338191cdb7d4c91ab075fd98c8",
		"portrait:cit01m": "b4f2d4e7bd8c9a7aa0aafc3941589d5d230f2633294d917d6e5f4b5300184277",
	}],
	"pon01e": ["单手举拳", "伸臂张掌", {
		"portrait:pon01e": "a99dbc4366e0f7c0b82bbefc3da6dd1d9a29ff99d0086ee2027027c47d053084",
		"portrait:pon01k": "b07f098cf4aaf41a28a9b6cffd559468ecc7f06ca3abaaa18d4f453c1bb9bd09",
	}],
	"pon01h": ["垂手举拳", "垂臂张掌", {
		"portrait:pon01h": "12caa7c5fd596c21698cd6218e4c43f80a06b35bd2a16e78e4637b8521cdaa75",
	}],
	"hiy07b": ["食指抵唇", "屈指靠近下巴", {
		"portrait:extra_hiy_002": "b47cc09649fb2131dae512276d0a3b0d2be0387b2899082ca9f7f0481dee483b",
		"portrait:extra_hiy_002_v275": "b2c029baf3afa9a94fe602d53fc66e2d51fd0283e9394e4c8a5c0a583a83b2cc",
		"portrait:hiy07b": "26a65b36998a24102f33356b0d2fc2a4fc12a3d63c1288fab3387c562f81fbea",
		"portrait:hiy07n": "f0ae22c97a6e157be7afc9cdbbaca1485633d4d43c6f730c596ea49de56d0bfe",
	}],
	"hiy02b": ["食指抵唇", "屈指靠近下巴", {
		"portrait:hiy02b": "4162c748f68286a4b0e609c0abf87dea4e37b8682d10dfa0adffa13a7aa99243",
		"portrait:hiy02n": "9df29dd0dc1ad3d4a102ea7cd85a292020f12dc74109694213f0b8f3bc4571dd",
	}],
}
var items := {}
var modes := {}
var ordering := {"portraits": [], "cg": []}
var keywords := {}
var current := ""
var tab := ""
var matches: Array = []
var query := ""
var level := -1
var choices: Array = []
var start := 0
var page_size := 6
var _art_titles := {}
var _aliases := {}
var _roots := {"portraits": {"children": {}}, "cg": {"children": {}}}
var _branches := {}
var _included := {}


func load_index() -> void:
	if not FileAccess.file_exists(FILE):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	if data is Dictionary:
		prepare(data)


func _admitted(row: Variant) -> bool:
	return row is Dictionary and row.get("eligible") is bool and row.eligible and row.get("id") is String and not row.id.is_empty()


func _register_aliases(card: Dictionary, mode: String) -> void:
	# 'aliases' is free text for search. Only explicit same-kind alias_ids
	# from admitted rows may resolve to a primary record for selection.
	var aliases: Variant = card.get("alias_ids", [])
	if not aliases is Array:
		return
	var prefix := "portrait:" if mode == "portraits" else "cg:"
	for key: Variant in aliases:
		if not key is String or not key.begins_with(prefix) or key.length() <= prefix.length():
			continue
		if _aliases.has(key) and _aliases[key] != card.id:
			_aliases[key] = ""
		else:
			_aliases[key] = card.id


func resolve(id: String) -> String:
	return id if items.has(id) else _aliases.get(id, "")


func prepare(data: Dictionary) -> void:
	for mode: String in FIELDS:
		var rows: Variant = data.get(mode, [])
		if not rows is Array:
			continue
		if mode == "cg":
			# An alias can sort before the known title. Index by the original
			# picture digest first; a similar filename does not prove identity.
			for card: Variant in rows:
				if not _admitted(card):
					continue
				var hash_key := str(card.get("sha256", ""))
				var group := str(card.get("group", ""))
				if hash_key.length() == 64 and group in TITLE_GROUPS:
					_art_titles[hash_key] = TitleNames.SCENES[TITLE_GROUPS.find(group)]
		for row: Variant in rows:
			if not _admitted(row) or items.has(row.id):
				continue
			items[row.id] = row
			modes[row.id] = mode
			_register_aliases(row, mode)
			ordering[mode].append(row.id)
			_index(mode, row)
			var names := PackedStringArray()
			for key: String in FIELDS[mode] + ["id", "asset_key", "source", "sources", "actor_id", "aliases", "alias_ids"]:
				names.append(_menu_value(row, key))
			if mode == "cg":
				names.append(field(row, "group"))
			keywords[row.id] = " ".join(names).to_lower()
		_number(_roots[mode])


# Share the stage's verified arm pose for search, labels and grouping.
# items and row() retain the original catalogue records for playback.
func _menu_value(row: Dictionary, key: String, fallback: String = "") -> String:
	if key == "pose" or key == "pose_id":
		var fix: Array = Slot.arm_pose(row)
		if not fix.is_empty():
			return fix[0] if key == "pose_id" else fix[1]
		if key == "pose" and row.get("eligible", false):
			var rule: Array = POSE_TEXT.get(row.get("pose_id", ""), [])
			if not rule.is_empty() and row.get(key, "") == rule[0]:
				var pin: String = rule[2].get(row.get("id", ""), "")
				if not pin.is_empty() and row.get("sha256", row.get("recipe_id", "")) == pin:
					return rule[1]
	return str(row.get(key, fallback))


func _identity(card: Dictionary, key: String) -> String:
	# Localised labels can coincide on separate drawings. Keep the source
	# actor, pose and camera identities, and never merge different leaf IDs.
	match key:
		"face", "variant":
			return card.id
		"actor":
			return str(card.get("actor_id", card.get("character_id", field(card, key))))
		"pose":
			return _menu_value(card, "pose_id", field(card, key))
		"group":
			return str(card.get("group", card.id))
	return field(card, key)


func _index(mode: String, card: Dictionary) -> void:
	var path := []
	var branch: Dictionary = _roots[mode]
	for key: String in FIELDS[mode]:
		var token := _identity(card, key)
		if not branch.children.has(token):
			var label := field(card, key)
			# Keep the same preferred expression when changing actors or outfits.
			var rank_label := label
			if key == "pose" and POSE_TEXT.has(token):
				rank_label = str(card.get(key, label)).strip_edges()
			branch.children[token] = {
				"token": token, "label": label, "caption": label, "rank_label": rank_label,
				"ids": [], "children": {}
			}
		branch = branch.children[token]
		branch.ids.append(card.id)
		path.append(branch)
	_branches[card.id] = path


func _number(parent: Dictionary) -> void:
	# Suffix-free labels stay available for semantic matching. Number any
	# equal sibling captions before filtering so a search cannot renumber them.
	var totals := {}
	var ordinal := {}
	for node: Dictionary in parent.children.values():
		totals[node.label] = int(totals.get(node.label, 0)) + 1
	for node: Dictionary in parent.children.values():
		if totals[node.label] > 1:
			ordinal[node.label] = int(ordinal.get(node.label, 0)) + 1
			node.caption = "%02d  %s" % [ordinal[node.label], node.label]
		if not node.children.is_empty():
			_number(node)


func caption(id: String, key: String) -> String:
	var depth: int = FIELDS[modes[id]].find(key)
	return _branches[id][depth].caption


func open(mode: String, saved: String) -> void:
	tab = mode
	current = ""
	saved = resolve(saved)
	if not ordering[mode].is_empty():
		current = saved if saved in ordering[mode] else ordering[mode].front()
	filter("")


func code(id: String) -> String:
	return id.trim_prefix("portrait:").trim_prefix("cg:").to_upper()


func event_title(card: Dictionary) -> String:
	var group := str(card.get("group", ""))
	if group in TITLE_GROUPS:
		return TitleNames.SCENES[TITLE_GROUPS.find(group)]
	return str(_art_titles.get(card.get("sha256", ""), card.get("group_name", "")))


func field(row: Dictionary, key: String) -> String:
	var value := _menu_value(row, key).strip_edges()
	if key == "camera" and value.is_empty():
		return "标准"
	if key == "group":
		var title := event_title(row)
		if not title.is_empty():
			return title
	if key == "variant" and value.to_upper() == code(row.id):
		return code(row.id)
	if value.is_empty() or value == "<null>":
		if key == "variant" or key == "face":
			return code(row.id)
		return "未分组"
	return value


func row() -> Dictionary:
	return items.get(current, {})


func filter(text: String) -> void:
	query = text.strip_edges().to_lower()
	var terms := query.split(" ", false)
	matches = []
	_included.clear()
	for id: String in ordering[tab]:
		var include := true
		for term in terms:
			if not keywords[id].contains(term):
				include = false
				break
		if include:
			matches.append(id)
			_included[id] = true
	list_level(-1)


func _group(depth: int) -> Array:
	var result: Array = []
	if current.is_empty():
		return result
	var active: Array = _branches[current]
	var parent: Dictionary = _roots[tab] if depth == 0 else active[depth - 1]
	for node: Dictionary in parent.children.values():
		var chosen := ""
		var best := -1
		var count := 0
		for id: String in node.ids:
			if not _included.has(id):
				continue
			count += 1
			if chosen == current:
				continue
			# Preserve an available expression across poses as a preference.
			# It has no role in identifying or counting the choices.
			var candidate: Array = _branches[id]
			var weight := 0
			for i in range(depth + 1, active.size()):
				if candidate[i].rank_label == active[i].rank_label:
					weight += 1 << (active.size() - i)
			if id == current or weight > best:
				chosen = id
				best = weight
		if count > 0:
			result.append({"text": node.caption, "token": node.token, "id": chosen, "count": count})
	return result


func list_level(depth: int) -> void:
	level = depth
	if level >= 0:
		choices = _group(level)
	else:
		choices = matches
	recenter()


func recenter() -> void:
	var offset := matches.find(current) if level < 0 else _group_index(choices, level)
	start = maxi(offset, 0) - posmod(maxi(offset, 0), page_size)


func _group_index(group: Array, depth: int) -> int:
	if not current.is_empty():
		var token: String = _branches[current][depth].token
		for i in group.size():
			if group[i].token == token:
				return i
	return -1


func shift(depth: int, step: int) -> String:
	var group: Array = matches if depth < 0 else _group(depth)
	if group.is_empty():
		return ""
	var at := matches.find(current) if depth < 0 else _group_index(group, depth)
	if at < 0:
		at = -1 if step > 0 else 0
	var next := posmod(at + step, group.size())
	return str(group[next]) if depth < 0 else str(group[next].id)


func select(id: String) -> void:
	current = id
	if level >= 0:
		list_level(level)
	else:
		recenter()


func page(step: int) -> void:
	var total := ceili(float(choices.size()) / page_size)
	start = posmod(floori(float(start) / page_size) + step, maxi(total, 1)) * page_size
