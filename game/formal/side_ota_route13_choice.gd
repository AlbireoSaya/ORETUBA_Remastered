extends RefCounted

const Author := preload("res://formal/ota_author_addendum.gd")

signal traced(reference: Dictionary, detail: Dictionary)

const SCENE := "13_3c0"
const SOURCE_SHA := "5f10f49ec6d8d0b2914c491db3ca0bf69b3dcb34f76b966df76b62f914d1eeec"
const PHASES := {9384: "prompt", 9418: "prompt_prepared", 9430: "prompt_marked",
	9448: "menu_prepared", 9528: "menu_marked", 9546: "choice_wait"}
const PREDECESSORS := {9418: 9384, 9430: 9418, 9448: 9430, 9528: 9448, 9546: 9528}
const RECORDS := {
	9384: "fc881d904ec815b5de7bd87cf0a8fb4cd9ddff34885db0bae7ba21ea8dd9f506",
	9418: "0280eea5ce7337e9d669618e92150694d4c53320c9c0fdcc5944f372c87e15ec",
	9430: "759bf3f7af27b17df3b27abec1ba9f492a3de6920113419c6ba38f198e1c5147",
	9448: "ca8659aefc6233a5c97265d5f24dbfbab3010cdc04f04a3ba9492b7011064133",
	9528: "d4f9fa65129bb45ef22b8355ba444331306e6fcdbdb95a5057baa807754c1560",
	9546: "a2067b93b83b2e6f2993c548c381b9345ceea83cccdd64b015f386fbee2a8e56",
	9558: "2a9dc6c3023757a6ecbeddcd9d367a581b2fc9e8b32f865f091367bdf3aba221",
	9668: "f15d6a30726ace88b5f099e913d33d1a90062f175355fdb4849c4d5720364f3b",
}
const DESTINATIONS := {
	"13_3c1": [72, "da5bc3c2fa049ded9df19a70402b7e3b6cd0de42288adb2e371e8b813fa15f86",
		"c1f94e491daa8f7de8462226fd6f34c94855fb3161ee1c6005f52d3f78e50d88"],
	"13_3c2": [136, "63f4d8a5043740944b945e770bf7638ce20897ce72f4f2b9892deba964e1f87b",
		"e9a29da788013a15c1edc7b5acda1449849efd70ffb25916814ddabd4bae9385"],
}


func source_action(ref: Dictionary, step: Dictionary) -> bool:
	return ref.get("scene") == SCENE and String(step.get("command", "")).begins_with("ota.route13.native_choice_")


static func source_position(ref: Dictionary, step: Dictionary) -> int:
	if ref.get("source") != "OTA" or ref.get("scene") != SCENE or ref.get("step") != step.get("id"):
		return -1
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if not site is Dictionary:
		return -1
	var pc := int(site.get("offset", -1))
	if step.get("id") != step_id(SCENE, pc) or origin.get("source_sha256") != SOURCE_SHA \
			or site.get("coordinate") != "TOB_FILE" or not RECORDS.has(pc) or site.get("record_sha256") != RECORDS[pc]:
		return -1
	return pc


static func execute_cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	if ref.get("source") != "OTA":
		return {}
	var pc := source_position(ref, step)
	if pc in [9546, 9558, 9668]:
		return {"site": pc, "record_sha256": RECORDS[pc]}
	var destination := destination_position(ref, step)
	if destination < 0:
		return {}
	return {"site": destination, "record_sha256": DESTINATIONS[ref["scene"]][2]}


func prepare(ref: Dictionary, step: Dictionary, local: Dictionary, visit: String, read_label: Callable) -> Dictionary:
	var pc := source_position(ref, step)
	if not PHASES.has(pc):
		return {}
	var args: Dictionary = step.get("args", {})
	var evidence: Dictionary = args.get("original_event", {})
	var menu: Dictionary = args.get("choice", {})
	if menu.get("id") != "ota-menu-9448" or menu.get("source_sha256") != SOURCE_SHA:
		return {}
	var active: Dictionary = local.get("route13_choice", {})
	var plan := {"kind": "continue"}
	match pc:
		9384:
			var prompt: String = evidence.get("chinese", {}).get("text_cn", "")
			if prompt.is_empty():
				return {}
			active = {"visit_id": visit, "prompt": prompt}
		_:
			if active.get("visit_id") != visit or active.get("position") != PREDECESSORS[pc]:
				return {}
	match pc:
		9430, 9528:
			var message: Dictionary = evidence.get("performance", {}).get("message", {})
			var expected := Author.menu_slot(SCENE, menu.id, pc, RECORDS[pc]) if Author.active() else (63 if pc == 9430 else 64)
			if expected < 0 or int(message.get("value", -1)) != expected:
				return {}
			active["read_slot"] = expected
		9448:
			var options: Array = menu.get("options", [])
			if options.size() != 2:
				return {}
			var displayed: Array[Dictionary] = []
			for i: int in range(options.size()):
				var row: Dictionary = options[i]
				var option_id := "row-%d" % i
				var write: Dictionary = row.get("write", {})
				if row.get("id") != option_id or int(row.get("input_value", -1)) != 20 + i \
						or write.get("bank") != "G0" or int(write.get("index", -1)) != 285 \
						or int(write.get("element", -1)) != 0 or int(write.get("value", -1)) != i \
						or int(row.get("after_wait", -1)) != 9558:
					return {}
				var label: String = read_label.call(row["label_ref"])
				if label.is_empty():
					return {}
				displayed.append({"id": option_id, "text": label, "enabled": true})
			active["options"] = displayed
		9546:
			var cancel: Dictionary = menu.get("cancel", {})
			if active.get("options", []).size() != 2 or not cancel.get("preserve_g285", false) \
					or not cancel.get("do_not_dispatch_choice", false) or not cursor_matches(ref, pc, RECORDS[pc]):
				return {}
			plan = {"kind": "choice", "options": active["options"], "prompt": active["prompt"], "ota_choice_cancel": true}
	active["position"] = pc
	local["route13_choice"] = active
	trace(ref, pc, visit, PHASES[pc], {"g285": flag(local)})
	return plan


func accept(ref: Dictionary, step: Dictionary, option: String, local: Dictionary, visit: String) -> Dictionary:
	var active: Dictionary = local.get("route13_choice", {})
	if source_position(ref, step) != 9546 or not cursor_matches(ref, 9546, RECORDS[9546]) \
			or active.get("visit_id") != visit or active.get("position") != 9546:
		return {}
	var menu: Dictionary = step.get("args", {}).get("choice", {})
	for row: Dictionary in menu.get("options", []):
		if row.get("id") != option:
			continue
		var input_value := int(row["input_value"])
		var value := int(row["write"]["value"])
		if input_value not in [20, 21] or value != input_value - 20:
			return {}
		var prior := flag(local)
		local["flags"]["285"] = value
		local["selected"][SCENE] = int(row["row"])
		active["position"] = 9558
		trace(ref, 9546, visit, "choice_accepted", {"input_value": input_value, "g285_before": prior, "g285": value,
			"next_site": 9558})
		return checked_destination(step, {"source": "OTA", "scene": SCENE, "original_offset": 9558})
	return {}


func dispatch(ref: Dictionary, step: Dictionary, local: Dictionary, visit: String, passes: Callable) -> Dictionary:
	var pc := source_position(ref, step)
	var active: Dictionary = local.get("route13_choice", {})
	if pc not in [9558, 9668] or active.get("visit_id") != visit or active.get("position") != pc \
			or not local.get("selected", {}).has(SCENE) or not cursor_matches(ref, pc, RECORDS[pc]):
		return {}
	var site: Dictionary = step.get("args", {}).get("native_site", {})
	if int(site.get("offset", -1)) != pc or site.get("rule") != "named_jump":
		return {}
	var taken: bool = passes.call(site, local)
	var native: Dictionary = site.get("target" if taken else "fallthrough", {})
	var destination := checked_destination(step, native)
	if destination.is_empty():
		return {}
	if taken:
		local.erase("route13_choice")
	else:
		active["position"] = int(native["original_offset"])
	trace(ref, pc, visit, "branch_taken" if taken else "condition_skipped", {"g285": flag(local),
		"next_scene": native["scene"], "next_site": int(native["original_offset"])})
	return destination


func apply_title(ref: Dictionary, step: Dictionary, local: Dictionary, visit: String) -> bool:
	var scene: String = ref.get("scene", "")
	var pc := destination_position(ref, step)
	var title: Array = step.get("args", {}).get("parameters", [])
	if pc < 0 or not cursor_matches(ref, pc, DESTINATIONS[scene][2]) \
			or title.size() != 1 or not title[0].get("decoded") is String:
		return false
	local["source_scene"] = scene
	local["source_scene_title"] = title[0]["decoded"]
	trace(ref, pc, visit, "destination_title", {"g285": flag(local)})
	return true


static func destination_position(ref: Dictionary, step: Dictionary) -> int:
	var scene: String = ref.get("scene", "")
	var expected: Array = DESTINATIONS.get(scene, [])
	if expected.is_empty() or ref.get("source") != "OTA" or ref.get("step") != step_id(scene, expected[0]) \
			or step.get("id") != ref["step"]:
		return -1
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if not site is Dictionary or int(site.get("offset", -1)) != expected[0] or site.get("coordinate") != "TOB_FILE" \
			or int(site.get("opcode", -1)) != 18 or origin.get("source_sha256") != expected[1] \
			or site.get("record_sha256") != expected[2]:
		return -1
	return int(expected[0])


static func cursor_matches(ref: Dictionary, pc: int, hash: String) -> bool:
	var cursor: Dictionary = ref.get("native_cursor", {})
	return cursor.get("source") == ref["source"] and cursor.get("scene") == ref["scene"] \
		and cursor.get("coordinate") == "TOB_FILE" and cursor.get("site") == pc and cursor.get("record_sha256") == hash


func flag(local: Dictionary) -> int:
	return int(local.get("flags", {}).get("285", 0))


func trace(ref: Dictionary, pc: int, visit: String, phase: String, extra: Dictionary) -> void:
	traced.emit({"source": ref["source"], "scene": ref["scene"], "step": ref["step"], "coordinate": "TOB_FILE",
		"site": pc, "visit_id": visit}, {"phase": phase}.merged(extra))


static func step_id(scene: String, pc: int) -> String:
	return "ota:%s:%d" % [scene, pc]


static func checked_destination(step: Dictionary, native: Dictionary) -> Dictionary:
	if native.get("source") != "OTA" or not native.get("scene") is String or not native.has("original_offset"):
		return {}
	var destination := {"source": "OTA", "scene": native["scene"],
		"step": step_id(native["scene"], int(native["original_offset"]))}
	return destination if step.get("candidates", []).has(destination) else {}
