extends RefCounted
## Fixed original entries exposed by the nine-page product directory.

const Progress := preload("res://formal/flow_product_progress.gd")
const Additional := preload("res://formal/flow_ota_additional_entry.gd")
const TITLE_PC := 21444
const EXTRA_PC := 16756
const NP_ENTRY := "NP:np-v101-bgi1539:sysprg.arc:title._bp@BP_FILE:3038:menu_entry:NP:np-v101-bgi1539:data01100.arc:start_oretuba"
const OTA_ENTRIES := {
	"OTA:title@SOB_CODE:21444:main_story:OTA:11_1a": {"heroine": "asuka", "menu": "title", "scene": "11_1a", "pc": 96, "action": 0},
	"OTA:title@SOB_CODE:21444:main_story:OTA:12_1a": {"heroine": "hiyoko", "menu": "title", "scene": "12_1a", "pc": 80, "action": 1},
	"OTA:title@SOB_CODE:21444:main_story:OTA:13_1a": {"heroine": "naru", "menu": "title", "scene": "13_1a", "pc": 104, "action": 2},
	"OTA:title@SOB_CODE:21444:main_story:OTA:14_1a": {"heroine": "kobato", "menu": "title", "scene": "14_1a", "pc": 132, "action": 3},
	"OTA:extra@SOB_CODE:16756:additional_story:OTA:61_2a": {"heroine": "kyo", "menu": "extra", "scene": "61_2a", "pc": 396, "tab": 1, "item": 1, "gate": 18},
	"OTA:extra@SOB_CODE:16756:additional_story:OTA:21_1a": {"heroine": "misaki", "menu": "extra", "scene": "21_1a", "pc": 976, "tab": 0, "item": 0, "gate": 7},
}


static func _heroine(id: String) -> String:
	return "asuka" if id == NP_ENTRY else String(OTA_ENTRIES.get(id, {}).get("heroine", ""))


static func ota_route(id: String) -> Dictionary:
	return OTA_ENTRIES.get(id, Additional.route(id))


static func known(id: String) -> bool:
	return id == NP_ENTRY or not ota_route(id).is_empty()


static func allowed(id: String, profile: Dictionary) -> bool:
	if not Additional.route(id).is_empty():
		return Additional.allowed(id, profile)
	return Progress.has_return(_heroine(id), profile)


static func verified_menu(ref: Dictionary, step: Dictionary, menu: String) -> bool:
	var site: Variant = step.get("origin", {}).get("site")
	var offset := TITLE_PC if menu == "title" else EXTRA_PC if menu == "extra" else 1232
	return (menu in ["main", "title", "extra"] and ref.get("source") == "OTA" and ref.get("scene") == menu
		and ref.get("step") == "ota-entry-" + menu and step.get("id") == ref.get("step")
		and step.get("kind") == "dispatch" and step.get("resolver") == "ota.open_entry"
		and site is Dictionary and site.get("coordinate") == "SOB_CODE"
		and site.get("offset") == offset)


static func selection(id: String, step: Dictionary) -> Dictionary:
	var expected := ota_route(id)
	if expected.is_empty():
		return {}
	var result := {}
	for row: Dictionary in step.get("args", {}).get("entries", []):
		var target: Dictionary = row.get("target", {})
		if target.get("source") != "OTA" or target.get("scene") != expected.scene or target.get("original_offset") != expected.pc:
			continue
		var selector: Dictionary = row.get("selector", {})
		var origin: Dictionary = row.get("origin", {}).get("site", {})
		if id in [Additional.OPENING, Additional.EPILOGUE]:
			if not Additional.matches_special_row(id, row, selector):
				return {}
		elif origin != step.get("origin", {}).get("site"):
			return {}
		elif expected.menu == "title":
			if row.get("kind") != "main_story" or selector.get("menu_action") != expected.action:
				return {}
			if expected.action == 3:
				var gate: Dictionary = row.get("gate", {})
				if gate.get("g3_recompute_if_zero", []) != [0.0, 1.0, 2.0] or gate.get("g3_nonzero_after_recompute") != true:
					return {}
		else:
			var gate: Dictionary = row.get("menu_gate", {})
			if (row.get("kind") != "additional_story" or selector.get("tab") != expected.tab or selector.get("item") != expected.item
					or gate.get("code") != 11468 or gate.get("g0") != expected.gate or gate.get("predicate") != "word != 0"):
				return {}
		if not result.is_empty():
			return {}
		result = row
	return result
