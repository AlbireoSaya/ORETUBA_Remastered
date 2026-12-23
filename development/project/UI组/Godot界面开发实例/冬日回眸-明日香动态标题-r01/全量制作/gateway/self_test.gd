extends RefCounted
## Copy only into a disposable test project. The shipped project never preloads
## this script. Pure tests do not create a window, a save slot or an audio bus.

const Rules := preload("res://motion/gateway/title_unlock.gd")
const Book := preload("res://motion/gateway/catalogue.gd")
const Titles := preload("res://main.gd")
const PEOPLE := ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]


static func run() -> Dictionary:
	var errors := []
	var hit := 0
	for mask in 128:
		var flags := {"extra": true, "bad_end": true, "asuka_after": true}
		var expected: Array[String] = []
		for i in PEOPLE.size():
			var done := (mask & (1 << i)) != 0
			flags[PEOPLE[i]] = done
			if done:
				expected.append(Titles.SCENE_IDS[i * 2])
				expected.append(Titles.SCENE_IDS[i * 2 + 1])
		if mask & 32:
			expected.append("tl2_bg1")
		var before := flags.duplicate()
		var actual := Rules.unlocked(flags)
		if before != flags or actual != expected:
			errors.append({"mask": mask, "got": actual, "expected": expected})
		else:
			hit += 1
	var invalid := {"asuka": 1, "kyo": "true", "hiyoko": null, "naru": -1, "ai": [], "kobato": {}, "misaki": "yes"}
	if not Rules.unlocked(invalid).is_empty():
		errors.append("non_boolean_endings")
	var book := Book.new()
	book.prepare({"portraits": [
		{"id": "a", "eligible": true, "actor": "甲", "outfit": "一", "pose": "坐", "face": "笑"},
		{"id": "b", "eligible": true, "actor": "甲", "outfit": "一", "pose": "坐", "face": "惊"},
		{"id": "c", "eligible": true, "actor": "甲", "outfit": "一", "pose": "立", "face": "惊"},
		{"id": "d", "eligible": true, "actor": "甲", "outfit": "一", "pose": "立", "face": "笑"},
		{"id": "e", "eligible": true, "actor": "乙", "outfit": "二", "pose": "立", "face": "笑"},
		{"id": "f", "eligible": false}, {"id": "g"}, {"id": "h", "eligible": "true"}, {"eligible": true}, null
	], "cg": [
		{"id":"j", "actor":"丙", "group":"组一", "variant":"一", "eligible":true},
		{"id":"k", "actor":"丙", "group":"组一", "variant":"二", "eligible":true}
	]})
	book.open("portraits", "a")
	if book.items.size() != 7 or book.matches.size() != 5 or book.shift(3, 1) != "d" or book.shift(4, -1) != "b" or book.shift(0, -1) != "e" or book.shift(-1, -1) != "e":
		errors.append("facets_and_gate")
	book.filter("甲 立")
	if book.matches != ["c", "d"] or book.shift(-1, 1) != "c":
		errors.append("narrow")
	book.filter("none")
	if not book.matches.is_empty() or not book.shift(-1, 1).is_empty():
		errors.append("empty")
	book.open("cg", "k")
	if book.shift(2, 1) != "j" or book.shift(1, 1) != "k":
		errors.append("event_variant")
	var aliases := Book.new()
	var digest := "a".repeat(64)
	aliases.prepare({"cg": [
		{"id":"cg:e_asu20", "group":"e_asu20", "sha256":digest, "eligible":true},
		{"id":"cg:asu20", "group":"asu20", "sha256":digest, "eligible":true},
		{"id":"cg:other_asu20", "group":"other_asu20", "sha256":"b".repeat(64), "eligible":true}
	]})
	aliases.open("cg", "cg:e_asu20")
	aliases.filter("冬日回眸")
	if aliases.matches != ["cg:e_asu20", "cg:asu20"] or not aliases.event_title(aliases.items["cg:other_asu20"]).is_empty():
		errors.append("verified_title_aliases")
	var merged := Book.new()
	merged.prepare({"cg": [
		{"id":"cg:asu20", "group":"asu20", "eligible":true, "alias_ids":["cg:e_asu20", "cg:conflict", "portrait:wrong"], "aliases":["OTA", "e_asu20", "cg:search_only"]},
		{"id":"cg:asu21", "group":"asu21", "eligible":true, "alias_ids":["cg:conflict"]},
		{"id":"cg:blocked", "eligible":false, "alias_ids":["cg:outside"]}
	]})
	merged.open("cg", "cg:e_asu20")
	merged.filter("OTA e_asu20")
	if merged.current != "cg:asu20" or merged.matches != ["cg:asu20"] or merged.resolve("cg:e_asu20") != "cg:asu20":
		errors.append("merged_alias")
	for bad: String in ["cg:conflict", "portrait:wrong", "cg:search_only", "cg:blocked", "cg:outside"]:
		if not merged.resolve(bad).is_empty():
			errors.append("invalid_alias_" + bad)
	var navigation := _full_index(errors)
	return {"ok": errors.is_empty(), "masks": hit, "failures": errors, "navigation": navigation}


static func _path(row: Dictionary, tab: String) -> Array:
	if tab == "portraits":
		return [row.actor_id, row.outfit, row.get("camera", "标准"), row.pose_id, row.id]
	return [row.actor, row.group, row.id]


static func _full_index(errors: Array) -> Dictionary:
	# Independently group the release directory by source metadata. Exercise
	# both directions of every sibling cycle as well as the actual clickable
	# choices; drawing and decoding are outside this logic-only check.
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://motion/catalog/index.json"))
	var book := Book.new()
	book.prepare(data)
	var report := {}
	for tab: String in ["portraits", "cg"]:
		var levels := 5 if tab == "portraits" else 3
		var scopes := {}
		var leaves := {}
		var ids := {}
		var order := []
		var alias_count := 0
		for row: Dictionary in data[tab]:
			if not row.get("eligible") is bool or not row.eligible:
				continue
			var path := _path(row, tab)
			ids[row.id] = path
			order.append(row.id)
			for alias: String in row.get("alias_ids", []):
				if book.resolve(alias) != row.id or not book.keywords[row.id].contains(alias.to_lower()) or book.items.has(alias):
					errors.append("alias_" + alias)
				alias_count += 1
			var prefix := []
			for depth in levels:
				var parent := JSON.stringify(prefix)
				if not scopes.has(parent):
					scopes[parent] = {"depth": depth, "by_token": {}}
				var keys: Dictionary = scopes[parent].by_token
				keys[path[depth]] = row.id
				prefix.append(path[depth])
		book.open(tab, "")
		if book.matches != order or ids.size() != order.size() or ids.is_empty():
			errors.append("catalogue_membership_" + tab)
			continue
		var counts := []
		counts.resize(levels)
		counts.fill(0)
		var shifts := 0
		var numbered := 0
		for node: Dictionary in scopes.values():
			var depth: int = node.depth
			var names: Array = node.by_token.keys()
			book.select(node.by_token[names[0]])
			book.list_level(depth)
			var labels := {}
			var targets := []
			for entry: Dictionary in book.choices:
				labels[entry.text] = true
				targets.append(ids[entry.id][depth])
				if entry.text != book.field(book.items[entry.id], Book.FIELDS[tab][depth]):
					numbered += 1
				if depth == levels - 1:
					leaves[entry.id] = true
			if targets != names or labels.size() != names.size():
				errors.append("missing_or_ambiguous_choice_" + tab + "_" + str(depth))
				return report
			counts[depth] += names.size()
			book.list_level(-1)
			for i in names.size():
				book.select(node.by_token[names[i]])
				for step: int in [-1, 1]:
					var target := book.shift(depth, step)
					if not ids.has(target) or ids[target][depth] != names[posmod(i + step, names.size())] or ids[target].slice(0, depth) != ids[book.current].slice(0, depth):
						errors.append("sibling_cycle_" + book.current + "_" + str(depth))
						return report
					shifts += 1
		if leaves.size() != order.size():
			errors.append("unreachable_leaves_" + tab)
		for i in order.size():
			book.select(order[i])
			if book.shift(-1, 1) != order[(i + 1) % order.size()] or book.shift(-1, -1) != order[posmod(i - 1, order.size())]:
				errors.append("full_cycle_" + tab)
				return report
		report[tab] = {"ids": order.size(), "clickable": leaves.size(), "levels": counts, "aliases": alias_count,
			"numbered": numbered, "facet_steps": shifts, "sequence_steps": order.size() * 2}
	return report
