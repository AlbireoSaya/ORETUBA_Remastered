extends RefCounted

const SOURCE_DEFAULT := 22
const SIZES := [16, 18, 25, 28, 30, 32]
const FONT := &"normal_font_size"
const BASE_META := &"ota_local_body_font"


static func annotations(scene: Dictionary) -> Dictionary:
	if scene.get("source") != "OTA":
		return {}
	var steps: Array = scene.get("steps", [])
	var by_step := {}
	var records := {}
	for index in steps.size():
		var action: Dictionary = steps[index]
		var origin: Dictionary = action.get("origin", {})
		var site: Variant = origin.get("site")
		if (action.get("kind") != "action"
				or origin.get("system") != "OTA" or not site is Dictionary
				or site.get("coordinate") != "TOB_FILE" or site.get("opcode") != 27
				or str(site.get("record_sha256", "")).length() != 64
				or action.get("id") != "ota:%s:%d" % [scene.scene, int(site.offset)]):
			continue
		var args: Dictionary = action.get("args", {})
		var parameters: Array = args.get("parameters", [])
		if (args.get("guard", {}).get("kind") != "always" or parameters.size() != 4
				or parameters[0].get("kind") != "integer" or int(parameters[0].get("signed", 0)) not in SIZES
				or parameters[1].get("kind") != "empty" or parameters[2].get("kind") != "empty"
				or parameters[3].get("kind") != "empty"):
			continue
		var next: Dictionary = args.get("next", {}).get("lexical", {})
		for candidate_index in range(index + 1, mini(index + 4, steps.size())):
			var candidate: Dictionary = steps[candidate_index]
			if candidate.get("kind") == "line":
				var page: Dictionary = candidate.get("ota_page", {})
				if (page.get("literal_pc") == next.get("offset", -1) and page.get("step") == candidate.id
						and next.get("kind") == "literal" and not by_step.has(candidate.id)):
					var position := {"source_px": int(parameters[0].signed), "site": int(site.offset),
						"literal_pc": int(page.literal_pc), "record_sha256": site.record_sha256}
					by_step[candidate.id] = position
					records[action.id] = position
				break
			var following: Variant = candidate.get("origin", {}).get("site")
			if (candidate.get("kind") != "action" or not following is Dictionary
					or int(following.get("opcode", -1)) not in [24, 104, 105, 118]
					or following.get("offset") != next.get("offset")
					or candidate.get("args", {}).get("guard", {}).get("kind") != "always"):
				break
			next = candidate.get("args", {}).get("next", {}).get("lexical", {})
	return {"by_step": by_step, "records": records}


static func set_text(label: RichTextLabel, text: String, page: Dictionary = {}) -> void:
	clear(label)
	var size: int = int(page.get("source_px", 0))
	if size in SIZES:
		var base := label.get_theme_font_size(FONT)
		var original := base if label.has_theme_font_size_override(FONT) else 0
		label.set_meta(BASE_META, original)
		# The candidate's normal text theme already incorporates its viewport scale.
		label.add_theme_font_size_override(FONT, maxi(1, roundi(base * float(size) / SOURCE_DEFAULT)))
	label.text = text


static func clear(label: RichTextLabel) -> void:
	if not label.has_meta(BASE_META):
		return
	var original: int = label.get_meta(BASE_META)
	label.remove_meta(BASE_META)
	if original > 0:
		label.add_theme_font_size_override(FONT, original)
	else:
		label.remove_theme_font_size_override(FONT)
