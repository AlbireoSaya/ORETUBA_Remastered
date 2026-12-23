extends RefCounted

const Compiled := preload("res://formal/ota_compiled_program.gd")
const Author := preload("res://formal/ota_author_addendum.gd")
const AudioChapter := preload("res://formal/side_ota_chapter_audio.gd")
const SOURCE := {
	"11_3d0": {
		"source_sha": "cdb860f74b6b20b31600d41c01d6c7789c076ecc02a99daba69b971dac7297bd",
		"cue": 10012, "cue_sha": "50ca2dfcb9503a3c7820fbc608461769d9aa7a820aa97b1f6f6367ecbf501a6f",
		"literal": 10043, "literal_sha": "5a36d5eabd5f379f342e8e59f11e9b2fe6a949579850680abec8563e0cfc9514",
		"prepare": 10089, "menu": 10119, "menu_sha": "7671b311253743636b83aa5ffffad7ad47319d65f9893fd3ff7a31aca94638e8",
		"wait": 10223, "use": 62226, "asset_key": "ota:voice.lpk:miy1046.ogg",
		"canonical": "file-sha256-0da6955792e119db4cc07a4986cf178480b34990d2ca1abf676e65140baa23da"},
	"12_4c0": {
		"source_sha": "8f0b1c4fc58b5ab040122e90199f5c5c09492ccb2df1fd81b6b1f4d7c643ab15",
		"cue": 19118, "cue_sha": "c8e273f13927a147ec1d56aaa12faad9dd3a10549e8dadb12afe264e4c90f917",
		"literal": 19151, "literal_sha": "6384127072c2ff2db3f487e81b6bee165b8d2bf6de82128d2e0ff804309f5",
		"prepare": 19185, "menu": 19215, "menu_sha": "153a6b2cfb615dab4456bb703d4af2e6fcabc31ddaf33980c472807fc6b20778",
		"wait": 19325, "use": 66075, "asset_key": "ota:voice.lpk:syu1546.ogg",
		"canonical": "file-sha256-0c77c7c1b727d017cf514bf41fe4ec2b6823a326c450a42e9fec38f929483071"},
}
const MENU_COMMAND := "ota.native_graph.native_choice_stage_pending"
const ACTION := "ota.choice_prompt_voice"
const ARM_KEY := "ota_choice_prompt"
const MANUAL_VOICE_META := &"ota_manual_voice"


static func cue_bound(location: Dictionary, action: Dictionary) -> bool:
	return _at(location, action, "cue", 24)


static func menu_bound(location: Dictionary, step: Dictionary) -> bool:
	return _at(location, step, "menu", 13)


static func wait_bound(location: Dictionary) -> bool:
	var context := _source(location.get("scene", ""))
	return not context.is_empty() and location.get("source") == "OTA" \
		and location.get("step") == _id(location.scene, int(context.wait))


static func prompt_action(location: Dictionary, menu_step: Dictionary, prompt: String, doc: Dictionary = {}) -> Dictionary:
	if not menu_bound(location, menu_step) or not Compiled.admits(location, menu_step) or prompt.is_empty():
		return {}
	if Author.active() and not _authored_prompt(doc, location.scene, menu_step):
		return {}
	return {"id": menu_step.id, "kind": "action", "command": ACTION, "wait": "complete",
		"origin": menu_step.origin.duplicate(true),
		"args": {"prompt": prompt, "source_menu_record": menu_step.duplicate(true), "message_visible": true}}


static func arm(host, location: Dictionary, action: Dictionary) -> Dictionary:
	if not cue_bound(location, action) or not Compiled.admits(location, action):
		return {"ok": false, "status": "ota_choice_voice_cue_unbound"}
	var binding := _source(location.scene)
	var args: Dictionary = action.get("args", {})
	var selected: Dictionary = args.get("performance", {}).get("selected", {})
	var resources: Array = args.get("resources", [])
	var where := _visit(location)
	if (where.is_empty() or selected.get("physical_slot") != 6 or selected.get("has_named_voice_operand") != true
			or resources.size() != 1 or args.get("next", {}).get("lexical", {}).get("offset") != binding.literal):
		return _result(binding.cue, "ota_choice_voice_cue_operands_unbound", false)
	var requested: Dictionary = resources.front()
	if (requested.get("source") != "OTA" or requested.get("scene") != location["scene"]
			or requested.get("use_id") != binding.use or requested.get("asset_key") != binding.asset_key
			or requested.get("site") != "tob:%d" % int(binding.cue)
			or Compiled.resource_canonical(requested) != binding.canonical):
		return _result(binding.cue, "ota_choice_voice_resource_unbound", false)
	var path := AudioChapter._path(host, location, requested, "voice_line")
	host._armed_voice = {"step": _id(location.scene, int(binding.menu)), "source": "OTA",
		"scene": location.scene, "path": path,
		ARM_KEY: {"visit": where, "cue": binding.cue, "status": "ready", "use_id": binding.use}}
	if path.is_empty():
		host._issue(location, requested, "voice", "ota_exact_choice_voice_unavailable")
		return _result(binding.cue, "choice_voice_unavailable").merged({"use_id": binding.use})
	return _result(binding.cue, "choice_voice_armed").merged({"use_id": binding.use, "path": path})


static func start(host, location: Dictionary, menu_step: Dictionary, enabled: bool) -> Dictionary:
	var binding := _source(location.get("scene", ""))
	if not menu_bound(location, menu_step) or not Compiled.admits_site(location, MENU_COMMAND, int(binding.menu)):
		return {"ok": false, "status": "ota_choice_voice_consumer_unbound"}
	var arm_data: Dictionary = host._armed_voice
	var saved: Dictionary = arm_data.get(ARM_KEY, {})
	if (saved.is_empty() or saved.get("visit") != _visit(location) or saved.get("cue") != binding.cue
			or saved.get("use_id") != binding.use or arm_data.get("step") != location.get("step")):
		return _result(binding.menu, "ota_choice_voice_arm_not_owned", false)
	if saved.get("status") != "ready":
		return _result(binding.menu, "choice_voice_already_entered").merged({"use_id": binding.use})
	saved["status"] = "entered"
	host._voice_path = ""
	if not enabled or host._muted:
		return _result(binding.menu, "voice_setting_off").merged({"use_id": binding.use})
	var path: String = arm_data.get("path", "")
	if path.is_empty():
		return _result(binding.menu, "choice_voice_unavailable").merged({"use_id": binding.use})
	var current: AudioStreamPlayer = host._start_sound("voice", path, false, 0.0, 0.0)
	if not is_instance_valid(current):
		host._issue(location, {"use_id": binding.use, "asset_key": binding.asset_key}, "voice", "ota_choice_voice_decode_failed")
		return _result(binding.menu, "choice_voice_unavailable").merged({"use_id": binding.use})
	# The existing mixer carries this active lane through a choice bookmark.
	current.set_meta(MANUAL_VOICE_META, true)
	return _result(binding.menu, "choice_voice_playing").merged({"use_id": binding.use, "path": path})


static func finish_choice(host, location: Dictionary, cfg64: int) -> bool:
	if not wait_bound(location) or _visit(location).is_empty():
		return false
	var tracked: Dictionary = host._armed_voice.get(ARM_KEY, {})
	if tracked.is_empty() or tracked.get("visit") != _visit(location) or tracked.get("status") != "entered":
		return false
	host._armed_voice = {}
	if (cfg64 & 0xff) != 0:
		host._stop_sound("voice")
	return true


static func rebase_snapshot(presentation: Dictionary, runtime: Dictionary, restored: Dictionary) -> Dictionary:
	if not wait_bound(restored) or runtime.get("event", {}).get("kind") != "choice":
		return presentation
	var before: Dictionary = runtime.get("reference", {}).merged({
		"epoch": runtime.get("epoch", ""), "visit_id": runtime.get("visit_id", ""),
	}, true)
	if not wait_bound(before) or before.scene != restored.scene or before.visit_id != restored.get("visit_id"):
		return presentation
	var old_visit := _visit(before)
	var new_visit := _visit(restored)
	if old_visit.is_empty() or new_visit.is_empty() or old_visit == new_visit:
		return presentation
	var binding := _source(restored.scene)
	var arm_data: Dictionary = presentation.get("armed_voice", {})
	var prompt: Dictionary = arm_data.get(ARM_KEY, {})
	if (arm_data.get("step") != _id(restored.scene, int(binding.menu))
			or arm_data.get("source") != "OTA" or arm_data.get("scene") != restored.scene
			or prompt.get("status") != "entered" or prompt.get("cue") != binding.cue
			or prompt.get("use_id") != binding.use or prompt.get("visit") != old_visit):
		return presentation
	var result := presentation.duplicate(false)
	result["armed_voice"] = arm_data.duplicate(true)
	result["armed_voice"][ARM_KEY]["visit"] = new_visit
	return result


static func _at(location: Dictionary, action: Dictionary, phase: String, opcode: int) -> bool:
	var scene: String = location.get("scene", "")
	var expected := _source(scene)
	if expected.is_empty() or location.get("source") != "OTA" or not Compiled.owns(location):
		return false
	var pc: int = expected[phase]
	var origin: Dictionary = action.get("origin", {})
	var pos: Dictionary = origin.get("site", {})
	return (location.get("step") == _id(scene, pc) and action.get("id") == location.get("step")
		and origin.get("system") == "OTA" and origin.get("source_sha256") == expected.source_sha
		and pos.get("coordinate") == "TOB_FILE" and pos.get("offset") == pc and pos.get("opcode") == opcode
		and pos.get("record_sha256") == expected[phase + "_sha"])


static func _source(scene: String) -> Dictionary:
	var previous: Dictionary = SOURCE.get(scene, {})
	if not Author.active():
		return previous
	var row := Author.voice(scene)
	if row.is_empty() or previous.is_empty() or row.get("slot") != 6:
		return {}
	var chain: Dictionary = row.chain
	return {"source_sha": chain.reserve.source_sha256,
		"cue": chain.reserve.offset, "cue_sha": chain.reserve.record_sha256,
		"literal": chain.literal.offset, "literal_sha": chain.literal.record_sha256,
		"prepare": chain.prepare.offset, "menu": chain.show_and_start_if_allowed.offset,
		"menu_sha": chain.show_and_start_if_allowed.record_sha256, "wait": chain.accept_input_wait.offset,
		"use": row.voice_use_id, "asset_key": row.asset_key, "canonical": previous.canonical}


static func _authored_prompt(doc: Dictionary, scene: String, menu_step: Dictionary) -> bool:
	var row := Author.voice(scene)
	if row.is_empty() or menu_step.get("args", {}).get("choice", {}).get("id") != row.menu_id:
		return false
	var literal: Dictionary = row.chain.literal
	for entry: Dictionary in doc.get("native_prompts", []):
		if entry.get("id") != row.prompt_step:
			continue
		var anchor: Dictionary = entry.get("origin", {}).get("site", {})
		return entry.get("line_ref") == row.prompt_line_ref and anchor.get("offset") == literal.offset \
			and anchor.get("sha256") == literal.record_sha256
	return false


static func _visit(location: Dictionary) -> Array[String]:
	var epoch: String = location.get("epoch", "")
	var visit: String = location.get("visit_id", "")
	var id: String = location.get("scene", "")
	var result: Array[String] = []
	if not epoch.is_empty() and not visit.is_empty():
		result.assign([epoch, visit, id])
	return result


static func _id(scene: String, site: int) -> String:
	return "ota:%s:%d" % [scene, site]


static func _result(site: int, status: String, ok := true) -> Dictionary:
	return {"ok": ok, "status": status, "site": site, "physical_slot": 6}
