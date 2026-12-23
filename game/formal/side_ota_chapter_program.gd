extends RefCounted
const FastArchive := preload("res://fast/archive.gd")

const SOURCE_FILE := "ota-source-11_1a-11_1b.json"
const EDGE_FILE := "ota-source-task-edges-r01.json"
const SOURCE_SHA := "90ff0ea8f387756ebc5b9adf0f2d02e2cf5dcb0c71656526e9a54e71d8145e8f"
const EDGE_SHA := "1881e72336fc1d02ff1ffebdc7682604a9c7a80731147288aa740719141e28cb"
const SCENE_TREE := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
const CONTINUOUS_SCENE := "11_2a"
const CONTINUOUS_FILE := "执行稿/r07/ota-test/11_2a.json"
const CONTINUOUS_SHA := "b14f5d75abc1614f59dac9e0bcb6a818adaff3c966227428c5a0ffe70f624fae"
const CONTINUOUS_TOB_SHA := "9d3e346f3266ec380600e95524da23d597233660c5be605b5882987d325842b5"
const SCENES := {
	"11_1a": {
		"hash": "d1453f6d5f29a9821f3584d386b23e51f475e891d99797e8a53ccb5ece7d3ab3",
		"tob": "8f3cd2f9a41a54062057125a3981b6abb9f63ed09e4fa78b6e29ddbb73e120c9",
		"entry": 96, "records": 106, "lines": 19, "fallbacks": 6},
	"11_1b": {
		"hash": "6c2332cc9a06c73cb2cb5892df483d803e35915986f131e238402cf23b9fb6d0",
		"tob": "84adbb658fc1f52a6624ae9235757e822aa87d708b5abdb828905502c1c8d6c2",
		"entry": 1104, "records": 1269, "lines": 271, "fallbacks": 108},
}
const Route13 = preload("res://formal/side_ota_route13_choice.gd")
const Compiled = preload("res://formal/ota_compiled_program.gd")
# Only these records and their exact asset uses have been bound for the two destinations.
const BRANCH_AUDIO := {
	"13_3c1": {
		103: [115, "3965cf7dd7e37268bf28476d13695237af22dc3d4f0490d6e8bcdfed3cbee34c", [67473, 67474]],
		128: [24, "8b72bd9d12d46153ddb598e7b02468938e762e7c285eb005a81ad8a170ee62f8", [67475]]},
	"13_3c2": {
		167: [115, "3965cf7dd7e37268bf28476d13695237af22dc3d4f0490d6e8bcdfed3cbee34c", [67488, 67489]],
		192: [24, "22d3e1d28266ac68b6739524005191b204c78eb4ce2dc8b3e4b346c95653fe3c", [67490]]},
}
const AUDIO := [24, 115, 116, 118, 120, 121]
const VISUAL := [34, 35, 37, 47, 48, 57, 59, 63, 73, 79, 80, 81, 82, 85,
	90, 91, 93, 94, 95, 97, 101, 102, 104, 105]
const AWAIT := [-1, 85, 91, 116]
const INLINE := [4, 18]
const TERMINAL := 8

var active := false
var error := ""
var _source: Dictionary
var _compiled: Dictionary
var _continuous_active := false


func configure(directory: String, manifest: Dictionary) -> bool:
	if Compiled.active():
		active = true
		return true
	var source_path := directory.path_join(SOURCE_FILE)
	var edges_path := directory.path_join(EDGE_FILE)
	if not FastArchive.file_exists(source_path) and not FastArchive.file_exists(edges_path):
		return true
	if (manifest.get("scene_tree_sha256") != SCENE_TREE
			or FastArchive.get_sha256(source_path) != SOURCE_SHA or FastArchive.get_sha256(edges_path) != EDGE_SHA):
		return _fail("OTA 两场原位队列、任务边或正式场树散列不符。")
	var listed: Dictionary = {}
	for row: Dictionary in manifest.get("scenes", []):
		if row.get("source") == "OTA" and SCENES.has(row.get("scene")):
			listed[row.scene] = row.sha256
	for scene: String in SCENES:
		if listed.get(scene) != SCENES[scene].hash:
			return _fail("OTA 正式场散列不符：" + scene)
	var doc: Variant = JSON.parse_string(FastArchive.get_file_as_string(source_path))
	if not doc is Dictionary or doc.get("source") != "OTA" or doc.get("coverage") != ["11_1a", "11_1b"] \
			or not doc.get("scene_order") is Array:
		return _fail("OTA 原位队列缺少完整两场。")
	for item: Dictionary in doc.scene_order:
		var scene: String = item.scene
		if not SCENES.has(scene) or _source.has(scene) \
				or int(item.original_entry.offset) != SCENES[scene].entry \
				or item.sequence.size() != SCENES[scene].records:
			return _fail("OTA 原位队列缺少已审场：" + scene)
		_source[scene] = item
	active = _source.size() == SCENES.size()
	var continuous := directory.path_join(CONTINUOUS_FILE)
	if FastArchive.file_exists(continuous):
		if FastArchive.get_sha256(continuous) != CONTINUOUS_SHA:
			return _fail("OTA 11_2a 试接入原位场稿散列不符。")
		_continuous_active = true
	return active


func owns(scene: Dictionary) -> bool:
	if Compiled.active():
		return Compiled.owns(scene)
	var name: String = scene.get("scene", "")
	var covered := _source.has(name) or (_continuous_active and name == CONTINUOUS_SCENE)
	return active and scene.get("source") == "OTA" and covered


static func original_tob_sha(scene: String) -> String:
	if scene == CONTINUOUS_SCENE:
		return CONTINUOUS_TOB_SHA
	if BRANCH_AUDIO.has(scene):
		return Route13.DESTINATIONS[scene][1]
	return SCENES.get(scene, {}).get("tob", "") 


static func branch_audio_bound(scene: String, action: Dictionary) -> bool:
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var pc := int(site.get("offset", -1))
	var expected: Array = BRANCH_AUDIO.get(scene, {}).get(pc, [])
	if expected.is_empty() or action.get("command") != "audio.ota_chapter" or origin.get("source_sha256") != original_tob_sha(scene):
		return false
	if expected[0] != site.get("opcode") or expected[1] != site.get("record_sha256"):
		return false
	var ids := []
	for resource: Dictionary in action.get("args", {}).get("resources", []):
		if resource.get("source") != "OTA" or resource.get("scene") != scene or resource.get("site") != "tob:%d" % pc:
			return false
		ids.append(int(resource.get("use_id", -1)))
	return ids == expected[2]


func apply(scene: Dictionary) -> Dictionary:
	var name: String = scene.scene
	if scene.has("ota_compiled_r01"):
		return Compiled.normalize(scene)
	if _compiled.has(name):
		return _compiled[name]
	if name == CONTINUOUS_SCENE:
		return _apply_continuous(scene)
	var owned: Dictionary = _source[name]
	if scene.get("entry") != owned.installed_entry:
		return _reject("OTA 正式场入口未匹配：" + name)
	var projected := _project(owned)
	if projected.is_empty():
		return {}
	var slots: Dictionary = projected.slots
	var lines: Dictionary = projected.lines
	var stock: Dictionary = {}
	for declaration: Dictionary in owned.installed_fallbacks:
		stock[declaration.id] = declaration
	if stock.size() != SCENES[name].fallbacks:
		return _reject("OTA 旧步骤集合不完整：" + name)
	var steps: Array = []
	var leading: Dictionary = {}
	var anchors: Dictionary = {}
	for step: Dictionary in scene.steps:
		var id: String = step.id
		var kind: String = step.kind
		if slots.has(id):
			var cues: Array = slots[id]
			leading[id] = cues[0].id
			steps.append_array(cues)
			anchors[id] = true
		if stock.has(id):
			var source_cue: Dictionary = stock[id]
			if kind != source_cue.kind or step.get("command") != source_cue.command \
					or step.get("priority") != "production_fallback" \
					or (source_cue.get("legacy_product_asset") != null \
						and step.get("media", {}).get("product_asset") != source_cue.legacy_product_asset):
				return _reject("OTA 旧演出注册与冻结稿不符：" + id)
			var legacy := step.duplicate(false)
			legacy["omit_legacy_cue"] = true
			steps.append(legacy)
			stock.erase(id)
			continue
		if kind == "line":
			if not lines.has(id) or int(step.line_ref.seq) != int(lines[id].sequence):
				return _reject("OTA 原正文锚未找到：" + id)
			var line := step.duplicate(false)
			line["ota_page"] = lines[id]
			# A voiced page is armed by its preceding op24; no production voice guess is needed.
			for key: String in ["voice", "voice_request", "voice_gate"]:
				line.erase(key)
			steps.append(line)
			lines.erase(id)
		elif id == owned.installed_exit.id and kind == "jump" and step.get("target") == owned.installed_exit.target:
			var exit := step.duplicate(false)
			exit["resolver"] = "ota.chapter_exit_at"
			exit["ota_original_exit"] = projected.exit
			steps.append(exit)
		else:
			return _reject("OTA 存在队列之外的正文或原调度：" + id)
	if not stock.is_empty() or not lines.is_empty() or slots.size() != anchors.size():
		return _reject("OTA 原位队列与正式步骤未全部接合：" + name)
	var scene_result := scene.duplicate(false)
	scene_result["steps"] = steps
	scene_result["cue_revision"] = SOURCE_SHA
	scene_result["cue_leading"] = leading
	scene_result["cue_leading"][owned.installed_entry] = action_id(name, SCENES[name].entry)
	_compiled[name] = scene_result
	return scene_result


func _apply_continuous(scene: Dictionary) -> Dictionary:
	if (scene.get("entry") != action_id(CONTINUOUS_SCENE, 420)
			or scene.get("candidate_status") != "reader_candidate_not_installable_on_current_trial"):
		return _reject("OTA 11_2a 未载入约定的试接入场稿。")
	var steps: Array = scene.steps.duplicate(false)
	var voice_pages := {}
	for line: Dictionary in steps:
		if line.get("kind") != "line":
			continue
		var site := int(line.get("ota_page", {}).get("voice_site", -1))
		if site >= 0:
			voice_pages[site] = line.id
	for index: int in steps.size():
		var step: Dictionary = steps[index]
		var original: Dictionary = step.get("origin", {}).get("site", {})
		if step.get("command") != "audio.ota_chapter" or original.get("opcode") != 24:
			continue
		var site := int(original.offset)
		if not voice_pages.has(site):
			return _reject("OTA 11_2a 选声没有对应原页：" + str(site))
		step = step.duplicate(true)
		step["args"]["story_step"] = voice_pages[site]
		steps[index] = step
	var projected := scene.duplicate(false)
	projected["steps"] = steps
	projected["cue_revision"] = CONTINUOUS_SHA
	_compiled[CONTINUOUS_SCENE] = projected
	return projected


func _project(owned: Dictionary) -> Dictionary:
	var name: String = owned.scene
	var slots: Dictionary = {}
	var lines: Dictionary = {}
	var prior_pc := -1
	var modal_visible := false
	var music_site := -1
	var voice_site := -1
	var last_literal: Dictionary = {}
	var last_mark: Dictionary = {}
	var exit: Dictionary
	for row: Dictionary in owned.sequence:
		var site: Dictionary = row.site
		var pc: int = int(site.offset)
		if site.get("source") != "OTA" or site.get("scene") != name or site.get("coordinate") != "TOB_FILE" \
				or pc <= prior_pc or String(site.record_sha256).length() != 64:
			return _reject("OTA 源记录坐标不完整：" + name)
		prior_pc = pc
		var rule: String = str(row.get("rule", ""))
		match rule:
			"tob.literal":
				if not last_literal.is_empty() or not last_mark.is_empty():
					return _reject("OTA 正文未落到原等待。")
				last_literal = row
				continue
			"tob.12":
				last_mark = row
				continue
			"tob.16":
				var page := _page(row, last_literal, last_mark)
				if page.is_empty() or lines.has(page.step):
					return _reject("OTA 正文/消息/确认原位置不匹配：" + str(pc))
				page["music_site"] = music_site
				page["voice_site"] = voice_site
				lines[page.step] = page
				last_literal = {}
				last_mark = {}
				voice_site = -1
				modal_visible = true
				continue
			"tob.terminator":
				continue
		if not last_literal.is_empty() or not last_mark.is_empty():
			return _reject("OTA 正文队列含等待前未识别动作：" + str(pc))
		var opcode := rule.trim_prefix("tob.").to_int() if rule.begins_with("tob.") else -1
		var guard: Variant = row.get("guard")
		var eye: bool = opcode == -1 and name == "11_1b" and pc == 1147 \
			and guard is Dictionary and guard.get("kind") == "original_expression" \
			and row.get("parameters", {}).get("mode") == 2 and int(row.next.lexical.offset) == 1595
		if not eye and (not guard is Dictionary or guard.get("kind") != "always" or guard.get("value") != 1):
			return _reject("OTA 调度缺少原条件实现：" + str(pc))
		if opcode == TERMINAL:
			exit = _exit(name, pc, row)
			continue
		if opcode == 114:
			modal_visible = false
		elif opcode == 115:
			music_site = pc
		elif opcode == 24:
			voice_site = pc
		var cue := _action(name, row, opcode, eye, modal_visible)
		var anchor: Variant = row.get("existing_cursor_anchor", {}).get("before_step")
		if cue.is_empty() or not anchor is String:
			return _reject("OTA 未识别原动作：" + str(pc))
		slots.get_or_add(anchor, []).append(cue)
	if lines.size() != SCENES[name].lines or exit.is_empty() or not last_literal.is_empty() or not last_mark.is_empty():
		return _reject("OTA 缺正文锚或原退场：" + name)
	return {"slots": slots, "lines": lines, "exit": exit}


func _page(wait: Dictionary, literal: Dictionary, mark: Dictionary) -> Dictionary:
	var data: Dictionary = wait.get("performance", {}).get("page", {})
	var anchor: Dictionary = wait.get("installed_text_anchor", {})
	var text: Dictionary = data.get("text", {})
	if literal.is_empty() or mark.is_empty() or anchor.is_empty() \
			or anchor != literal.get("installed_text_anchor") or anchor != mark.get("installed_text_anchor") \
			or data.get("literal", {}).get("offset") != literal.site.offset \
			or data.get("literal", {}).get("raw_sha256") != literal.site.record_sha256 \
			or data.get("message_mark", {}).get("offset") != mark.site.offset \
			or data.get("message_mark", {}).get("record_sha256") != mark.site.record_sha256 \
			or data.get("message") != mark.get("performance", {}).get("message", {}).get("value") \
			or text.get("seq") != anchor.line_ref.seq:
		return {}
	return {"step": anchor.step_id, "sequence": int(text.seq), "message": int(data.message),
		"literal_pc": int(literal.site.offset), "literal_sha256": literal.site.record_sha256,
		"mark_pc": int(mark.site.offset), "mark_sha256": mark.site.record_sha256,
		"wait_pc": int(wait.site.offset), "wait_sha256": wait.site.record_sha256,
		"next_pc": int(wait.next.lexical.offset)}


func _action(scene: String, row: Dictionary, opcode: int, eye: bool, visible: bool) -> Dictionary:
	var command: String
	if opcode in INLINE:
		command = "ota.chapter_state"
	elif opcode == 114:
		command = "ota.chapter_message"
	elif opcode in AUDIO:
		command = "audio.ota_chapter"
	elif opcode in VISUAL or eye:
		command = "ota.chapter_visual"
	else:
		return {}
	var pc: int = int(row.site.offset)
	var args := {
		"parameters": row.get("parameters", []), "performance": row.get("performance", {}),
		"resources": row.get("resources", []), "guard": row.guard, "rule": str(row.get("rule", "")),
		"next": row.next, "story_step": row.get("existing_cursor_anchor", {}).get("before_step", ""),
		"message_visible": visible,
	}
	var cue := {"id": action_id(scene, pc), "kind": "action", "command": command,
		"args": args, "wait": "complete" if opcode in AWAIT else "none", "native_dispatched": true,
		"origin": {"system": "OTA", "source_sha256": SCENES[scene].tob,
			"site": {"coordinate": "TOB_FILE", "offset": pc, "opcode": opcode,
				"record_sha256": row.site.record_sha256}}}
	if opcode in INLINE:
		cue["resolver"] = "ota.chapter_state_at"
	return cue


func _exit(scene: String, pc: int, row: Dictionary) -> Dictionary:
	var known := {"11_1a": [3385, "11_1b", 1104], "11_1b": [37603, "11_2a", 420]}
	var target: Array = known[scene]
	var instruction: Variant = row.get("next", {}).get("control")
	if pc != target[0] or row.get("parameters", []).size() != 2 \
			or String(row.parameters[1].get("decoded", "")).to_lower() != target[1] \
			or not instruction is Dictionary or instruction.get("if_taken", {}).get("position") != "%s@%d" % [target[1], target[2]]:
		return {}
	return {"offset": pc, "scene": target[1], "original_offset": target[2],
		"record_sha256": row.site.record_sha256}


static func action_id(scene: String, offset: int) -> String:
	return "ota:%s:%d" % [scene, offset]


func _fail(reason: String) -> bool:
	error = reason
	return false


func _reject(reason: String) -> Dictionary:
	error = reason
	return {}
