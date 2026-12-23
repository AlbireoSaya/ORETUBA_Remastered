extends RefCounted

# OT sr_02.sob. Actor indexes are the 13 handles in the source array at +22419.
# The positions originate in func_lib +126808 calls. The seven caption
# positions come from the original picture origins bound by the media pack.
const INITIAL_POSITIONS := [
	Vector2(133, 600), Vector2(262, -604), Vector2(0, 600),
	Vector2(800, 0), Vector2(800, 0), Vector2(800, 0),
]
# 14 pairs from the original arrays at +22355 (timer) and +22299 (handle).
const CAPTION_CUES := [
	[14000, 6], [25000, -1], [26000, 7], [36000, -1],
	[37000, 8], [47500, -1], [48000, 9], [53500, -1],
	[54000, 10], [59500, -1], [60000, 11], [65000, -1],
	[65500, 12], [71000, -1],
]
const ACTOR_MOTIONS := {
	9692: [0, 0], 10136: [1, 0], 10580: [2, 0],
	11024: [3, 0], 11364: [4, 0], 11704: [5, 0],
	11964: [4, 0], 12120: [5, 0], 12380: [4, 0], 12536: [5, 0],
	12976: [1, 1000, Vector2(-538, 0)], 13416: [2, 1000, Vector2(800, 0)],
	13960: [0, 0, Vector2(133, 600)], 14400: [4, 3000, Vector2(534, 0)],
	14840: [5, 3000, Vector2(0, 0)],
}
const SEAM_COLOR := Color8(255, 254, 249)
const RET_PC := 21500
const NATURAL_MARK_PC := 20984

const PROLOGUE := [
	[4196, "background", 4036, 600],
	[4532, "hold"],
	[4680, "fill", Color.WHITE], [4840, "background", 4752, 0],
	[5140, "hold"],
	[5288, "fill", Color.WHITE], [5448, "background", 5360, 0],
	[5748, "hold"], [5868, "fill", Color.BLACK],
	[6096, "actors"], [9332, "hold"],
	[9692, "motion"], [9776, "hold"],
	[10136, "motion"], [10220, "hold"],
	[10580, "motion"], [10664, "hold"],
	[11024, "motion"], [11364, "motion"], [11704, "motion"], [11788, "hold"],
	[11964, "motion"], [12120, "motion"], [12204, "hold"],
	[12380, "motion"], [12536, "motion"],
	[12976, "motion"], [13416, "motion"], [13500, "hold"],
	[13960, "motion"], [14400, "motion"], [14840, "motion"], [14924, "hold"],
	[15044, "wipe"], [15120, "clear_actors"], [15220, "hold"],
]
const CARD_PCS := [15320, 15688, 16016, 16344, 16672, 17000, 17328, 17656,
	17984, 18312, 18640, 18968, 19296, 19624, 19952, 20252]
const CARD_HOLD_PCS := [15456, 15824, 16152, 16480, 16808, 17136, 17464, 17792,
	18120, 18448, 18776, 19104, 19432, 19760, 20088, 20388]
const OVERLAY_LOAD_PCS := [4372, 4464, 4952, 5044, 5560, 5652, 7228, 7320, 7412,
	7504, 7596, 7688, 7780]
# The first six handles are C11, C12, C13, C01, C02, C03, not file-load order.
const ACTOR_LOAD_ORDER := [0, 2, 4, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12]


static func compile(program: Dictionary) -> Dictionary:
	if program.get("source") != "OT" or program.get("scene") != "sr_02.sob":
		return {}
	if not program.get("original_program") is Dictionary:
		return {}
	var raw: Dictionary = program["original_program"]
	if (raw.get("ret_pc") != RET_PC or not raw.get("natural_mark") is Dictionary
			or raw["natural_mark"].get("pc") != NATURAL_MARK_PC):
		return {}
	if not raw.get("start_bgm") is Dictionary or not raw.get("mask") is Dictionary:
		return {}
	var bgm: Dictionary = raw.get("start_bgm", {})
	var mask: Dictionary = raw.get("mask", {})
	if bgm.get("pc") != 3948 or bgm.get("id") != 94 or not _valid_file(bgm):
		return {}
	if mask.get("pc") != 4280 or not _valid_asset(mask):
		return {}

	var bases := _index(raw.get("scene_base", []), 3)
	var cards := _index(raw.get("credits_card", []), 16)
	var overlays := _index(raw.get("overlays", []), 13)
	var cuts := _index(raw.get("cross", []), 35)
	var rules := _index(raw.get("rule", []), 4)
	var holds := _index(raw.get("absolute_hold_points_ms", []), 28)
	var motions := _index(raw.get("timeline_transforms", []), 15)
	if [bases, cards, overlays, cuts, rules, holds, motions].any(func(rows): return rows.is_empty()):
		return {}

	var actors: Array[Dictionary] = []
	for actor_index: int in ACTOR_LOAD_ORDER:
		var asset: Dictionary = overlays.get(OVERLAY_LOAD_PCS[actor_index], {})
		if not _valid_asset(asset):
			return {}
		actors.append(asset)

	var cues: Array[Dictionary] = []
	for row: Array in PROLOGUE:
		var pc: int = row[0]
		var kind: String = row[1]
		var cue: Dictionary
		match kind:
			"background":
				cue = _transition(pc, cuts, rules, bases.get(row[2], {}), row[3])
			"fill":
				cue = _transition(pc, cuts, rules, {}, 0, row[2])
			"wipe":
				cue = _transition(pc, cuts, rules, {}, 0, Color.WHITE)
				cue["kind"] = "wipe"
			"hold":
				cue = _hold(pc, holds)
			"motion":
				cue = _motion(pc, motions)
			_:
				cue = {"pc": pc, "kind": kind}
		if not cue.has("pc"):
			return {}
		cues.append(cue)

	for index in CARD_PCS.size():
		var load_pc: int = CARD_PCS[index]
		var hold_pc: int = CARD_HOLD_PCS[index]
		var card: Dictionary = cards.get(load_pc, {})
		if not _valid_asset(card):
			return {}
		cues.append(_transition(load_pc + 60, cuts, rules, card, 0))
		cues.append(_hold(hold_pc, holds))
		if index + 1 < CARD_PCS.size():
			cues.append(_transition(hold_pc + (120 if index == 0 else 80),
				cuts, rules, {}, 0, SEAM_COLOR))
	cues.append(_transition(20508, cuts, rules, {}, 0, Color.BLACK))
	if cues.any(func(cue: Dictionary): return not cue.has("pc")):
		return {}
	if cues[-2].get("until") != 224500:
		return {}
	return {"bgm": bgm, "mask": mask, "actors": actors, "cues": cues}


static func _index(raw: Variant, count: int) -> Dictionary:
	if not raw is Array or raw.size() != count:
		return {}
	var result := {}
	for row: Variant in raw:
		if not row is Dictionary or not _integral(row.get("pc")):
			return {}
		var pc := int(row["pc"])
		if result.has(pc):
			return {}
		result[pc] = row
	return result


static func _transition(pc: int, cuts: Dictionary, rules: Dictionary, asset: Dictionary,
		crop_y: int, fill := Color.TRANSPARENT) -> Dictionary:
	var rule := rules.has(pc)
	var duration: Variant = rules.get(pc, cuts.get(pc, {})).get("duration_ms")
	if not _integral(duration) or duration <= 0 or (fill.a == 0 and not _valid_asset(asset)):
		return {}
	return {"pc": pc, "kind": "transition", "asset": asset, "crop_y": crop_y,
		"fill": fill, "rule": rule, "duration": int(duration)}


static func _hold(pc: int, holds: Dictionary) -> Dictionary:
	var until: Variant = holds.get(pc, {}).get("threshold_ms")
	if not _integral(until) or until <= 0:
		return {}
	return {"pc": pc, "kind": "hold", "until": int(until)}


static func _motion(pc: int, motions: Dictionary) -> Dictionary:
	var row: Dictionary = motions.get(pc, {})
	var duration: Variant = row.get("duration_ms")
	var path: Variant = row.get("source_path")
	if not _integral(duration) or duration <= 0 or not path is String or not ACTOR_MOTIONS.has(pc):
		return {}
	var points: Array[Vector3] = []
	var tuple := RegEx.new()
	tuple.compile("\\(\\s*(-?\\d+),\\s*(-?\\d+),\\s*(\\d+)\\)")
	for found in tuple.search_all(path):
		points.append(Vector3(float(found.get_string(1)), float(found.get_string(2)), float(found.get_string(3)) / 255.0))
	if points.is_empty() or points.size() > 2:
		return {}
	var site: Array = ACTOR_MOTIONS[pc]
	return {"pc": pc, "kind": "motion", "index": site[0], "delay": site[1] as int,
		"reset": site[2] if site.size() == 3 else null, "duration": int(duration), "points": points}


static func _valid_asset(asset: Dictionary) -> bool:
	var size: Variant = asset.get("size")
	var origin: Variant = asset.get("origin")
	return (_valid_file(asset) and size is Array and size.size() == 2
		and origin is Array and origin.size() == 2
		and _integral(size[0]) and _integral(size[1]) and size[0] > 0 and size[1] > 0
		and _integral(origin[0]) and _integral(origin[1]))


static func _valid_file(asset: Dictionary) -> bool:
	return asset.get("file") is String and str(asset["file"]).begins_with("res://media/")


static func _integral(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(value) and value == int(value)
