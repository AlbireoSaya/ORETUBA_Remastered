extends RefCounted
## Original OTA TOB op115. The existing renderer supplies the two audio owners.

const AudioCore = preload("res://formal/presentation_audio_ot.gd")


static func run(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var pc := int(site.get("offset", -1))
	if (location.get("source") != "OTA" or site.get("coordinate") != "TOB_FILE"
			or site.get("opcode") != 115 or pc < 0 or origin.get("locator") != location.get("scene")
			or location.get("step") != action.get("id")):
		return {"ok": false, "status": "ota_music_source_position_unbound", "site": pc}
	if host._muted:
		return {"ok": true, "status": "muted", "site": pc}
	var args: Dictionary = action.get("args", {})
	if args.get("operation") == "play":
		return AudioCore._play(host, args, pc)
	if args.get("operation") == "stop":
		if not host._audio.has(AudioCore.MAIN):
			# A second request for zero immediately clears a fading prior owner.
			args = args.merged({"fade_ms": 0}, true)
		return AudioCore._stop(host, args, pc)
	return {"ok": false, "status": "ota_music_operation_unbound", "site": pc}
