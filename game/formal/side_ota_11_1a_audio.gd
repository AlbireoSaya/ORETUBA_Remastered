extends RefCounted

const BGM := preload("res://formal/presentation_audio_ot.gd")
const SOURCE_HASH := "8f3cd2f9a41a54062057125a3981b6abb9f63ed09e4fa78b6e29ddbb73e120c9"
const SOURCE_OPCODES := {141: 115, 3281: 115, 3346: 116}
const INTRO := {"source": "OTA", "scene": "11_1a", "site": "tob:141",
	"use_id": 60846, "asset_key": "ota:bgm.lpk:bgm53a.ogg"}
const LOOP := {"source": "OTA", "scene": "11_1a", "site": "tob:141",
	"use_id": 60847, "asset_key": "ota:bgm.lpk:bgm53b.ogg"}


static func run(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var pc := int(site.get("offset", -1))
	if (location.get("source") != "OTA" or location.get("scene") != "11_1a"
			or location.get("step") != "ota:11_1a:%d" % pc or action.get("id") != location.get("step")
			or origin.get("system") != "OTA" or origin.get("source_sha256") != SOURCE_HASH
			or site.get("coordinate") != "TOB_FILE" or not SOURCE_OPCODES.has(pc)
			or int(site.get("opcode", -1)) != SOURCE_OPCODES[pc]):
		return {"ok": false, "status": "ota_11_1a_bgm_source_position_unbound"}
	if host._muted:
		return {"ok": true, "status": "muted", "site": pc}
	match pc:
		141:
			var intro: Dictionary = host._catalog.find(location, INTRO, "audio", true)
			var loop: Dictionary = host._catalog.find(location, LOOP, "audio", true)
			return BGM._play(host, {"track": 53, "fade_ms": 0, "loop_enabled": true,
				"intro": intro.get("files", {}).get("main", ""),
				"loop": loop.get("files", {}).get("main", "")}, pc)
		3281:
			return BGM._stop(host, {"fade_ms": 1200}, pc)
		3346:
			var generation: int = host._generation
			while BGM._transition_active(host) and generation == host._generation:
				await host.get_tree().process_frame
			if generation != host._generation:
				return {"ok": false, "status": "superseded", "site": pc}
			return {"ok": true, "status": "transition_complete", "site": pc}
	return {"ok": false, "status": "ota_11_1a_bgm_source_position_unbound"}
