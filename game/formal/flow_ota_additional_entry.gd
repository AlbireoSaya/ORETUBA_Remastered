extends RefCounted
## Original MAIN and EXTRA roots that are owned by the existing nine-page map.

const OPENING := "OTA:main@SOB_CODE:1232:opening:OTA:50_1"
const EPILOGUE := "OTA:extra@SOB_CODE:13460:additional_epilogue:OTA:54_1"
const EXTRA_PREFIX := "OTA:extra@SOB_CODE:16756:additional_story:OTA:"
const EXTRA := {
	"22_1a": {"pc": 304, "tab": 0, "item": 1, "gate": 8},
	"23_1a": {"pc": 732, "tab": 0, "item": 2, "gate": 9},
	"24_1a": {"pc": 488, "tab": 0, "item": 3, "gate": 10},
	"31_1": {"pc": 588, "tab": 0, "item": 4, "gate": 11},
	"32_1": {"pc": 508, "tab": 0, "item": 5, "gate": 12},
	"33_1": {"pc": 504, "tab": 0, "item": 6, "gate": 13},
	"34_1": {"pc": 540, "tab": 0, "item": 7, "gate": 14},
	"41_1": {"pc": 120, "tab": 0, "item": 8, "gate": 15},
	"42_1": {"pc": 448, "tab": 0, "item": 9, "gate": 16},
	"61_1a": {"pc": 356, "tab": 1, "item": 0, "gate": 17},
	"62_1a": {"pc": 516, "tab": 1, "item": 2, "gate": 19},
	"63_1a": {"pc": 192, "tab": 1, "item": 3, "gate": 20},
	"64_1a": {"pc": 156, "tab": 1, "item": 4, "gate": 21},
	"64_2a": {"pc": 424, "tab": 1, "item": 5, "gate": 22},
	"64_3a": {"pc": 316, "tab": 1, "item": 6, "gate": 23},
}
const PERSISTENT_COMPLETION_WORDS := ["5", "6", "7", "8", "9", "10", "11", "12", "13", "14",
	"15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "26", "249", "253"]


static func entries() -> Array[String]:
	var ids: Array[String] = [OPENING, EPILOGUE]
	for scene: String in EXTRA:
		ids.append(EXTRA_PREFIX + scene)
	return ids


static func route(id: String) -> Dictionary:
	if id == OPENING:
		return {"menu": "main", "scene": "50_1", "pc": 464, "kind": "opening"}
	if id == EPILOGUE:
		return {"menu": "extra", "scene": "54_1", "pc": 96, "kind": "additional_epilogue"}
	if not id.begins_with(EXTRA_PREFIX):
		return {}
	var scene := id.trim_prefix(EXTRA_PREFIX)
	var original: Dictionary = EXTRA.get(scene, {})
	if original.is_empty():
		return {}
	return original.merged({"menu": "extra", "scene": scene, "kind": "additional_story"})


static func allowed(id: String, profile: Dictionary) -> bool:
	var flags: Variant = profile.get("side_ota", {})
	return flags is Dictionary and passes(id, flags)


static func passes(id: String, flags: Dictionary) -> bool:
	if id == OPENING:
		return flags.get("249", 0) is int and flags.get("249", 0) == 0
	if id == EPILOGUE:
		return (word(flags, "24") & 1) != 0 and flags.get("253", 0) is int and flags.get("253", 0) == 0
	var entry := route(id)
	return not entry.is_empty() and word(flags, str(entry["gate"])) != 0


static func word(flags: Dictionary, key: String) -> int:
	var current: Variant = flags.get(key, 0)
	# Original persistent words are integers. Temporary UI values and strings
	# do not carry an original completion write.
	return current if current is int else 0


static func matches_special_row(id: String, row: Dictionary, selector: Dictionary) -> bool:
	var site: Dictionary = row.get("origin", {}).get("site", {})
	if site.get("coordinate") != "SOB_CODE":
		return false
	if id == OPENING:
		return (row.get("kind") == "opening" and selector.get("g0") == 249
			and selector.get("op") == "eq" and selector.get("value") == 0 and site.get("offset") == 1232)
	if id == EPILOGUE:
		var words: Variant = selector.get("g0", [])
		var gates: Variant = row.get("gate", {}).get("all")
		return (row.get("kind") == "additional_epilogue"
			and words is Array and words.size() == 2 and words[0] == 24 and words[1] == 253
			and selector.get("op") == "g24_bit_and_not_g253" and site.get("offset") == 13460
			and gates is Array and gates.size() == 2 and gates[0] is Dictionary and gates[1] is Dictionary
			and gates[0].get("g0_index") == 24 and gates[0].get("low_bit") == 1
			and gates[1].get("g0_index") == 253 and gates[1].get("eq") == 0
			and row.get("writes", {}).get("255") == 1 and row.get("writes", {}).get("282") == 1
			and row.get("writes", {}).get("283_name") == "54_1")
	return false
