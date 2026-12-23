extends RefCounted

const COMMAND := "ota.shared_voice_exit"
const EXIT := {
	"11_5d": [38783, 38890], "12_1e": [49663, 49770], "13_2b": [51125, 51232],
	"21_3b": [7755, 7862], "22_2f": [13545, 13652], "23_2a": [12941, 13048],
	"24_5b": [10201, 10308], "24_5c": [10818, 10925], "54_1": [6018, 6145],
	"61_2b": [3203, 3310], "62_1b": [1649, 1756], "63_1b": [9056, 9163],
	"64_1a": [5112, 5219], "64_2a": [12160, 12267], "64_3a": [10072, 10179],
	"sc_04": [13286, 13393], "sc_05": [21331, 21438], "sc_06": [21728, 21835],
	"sc_07": [9958, 10065], "sc_08": [10924, 11031], "sc_09": [14311, 14418], "sc_10": [21542, 21649],
}
const STOP_SHA := "58cf4b21e6564dd3c1a1fc3a1d3a2004d6ddf7d1a2284ef827b5058972520531"
const EPILOGUE_STOP_SHA := "dcadb35a6e519ba921a743e73cfd0b7fb56439b18db566d3d3558f18a1a035b5"
const SLOT := 6
const PENDING := "shared_voice_exit_pending"


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	var scene: String = ref.get("scene", "")
	var expected: Array = EXIT.get(scene, [])
	if ref.get("source") != "OTA" or expected.is_empty():
		return {}
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	var id := "ota:%s:%d" % [scene, expected[0]]
	var hash := EPILOGUE_STOP_SHA if scene == "54_1" else STOP_SHA
	if (ref.get("step") != id or step.get("id") != id or origin.get("system") != "OTA"
			or not site is Dictionary or site.get("coordinate") != "TOB_FILE"
			or site.get("offset") != expected[0] or site.get("record_sha256") != hash):
		return {}
	return {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE", "site": expected[0], "record_sha256": hash}


static func bind(ref: Dictionary, step: Dictionary, successor: Dictionary) -> bool:
	var at := cursor(ref, step)
	if at.is_empty() or step.get("kind") != "action" or step.get("native_dispatched") != true:
		return false
	var next_pc: int = EXIT[at.scene][1]
	var args: Dictionary = step.get("args", {})
	var original: Dictionary = args.get("parameters", {})
	var links: Dictionary = args.get("next", {})
	var review: Dictionary = links.get("reviewed_return", {})
	var proof: Dictionary = review.get("source", {})
	var next_proof: Dictionary = review.get("immediate_lexical_successor", {})
	var next_hash: String = next_proof.get("raw_sha256", "")
	var saved_write: Variant = 253 if at.scene == "54_1" else null
	var tob: String = step.origin.get("source_sha256", "")
	var calls: Array = original.get("direct_h676_calls", [])
	if calls.size() != 1 or not calls[0] is Dictionary:
		return false
	var stop: Dictionary = calls[0]
	if stop.get("bank") != 676 or stop.get("inline_offset") != 20 or stop.get("slot") != SLOT:
		return false
	if (original.get("h676_role") != "main_purpose" or original.get("state_write") != saved_write
			or original.get("source_sha256") != tob or proof.get("source_sha256") != tob
			or original.get("record_sha256") != at.record_sha256 or proof.get("raw_sha256") != at.record_sha256
			or original.get("end") != next_pc or proof.get("end") != next_pc or links.get("lexical", {}).get("offset") != next_pc
			or review.get("inline_h676") != calls or review.get("also_writes") != saved_write
			or next_hash.is_empty() or next_proof.get("source_sha256") != tob
			or next_proof.get("id") != original.get("next")):
		return false
	var next_site: Variant = successor.get("origin", {}).get("site")
	if next_site is Dictionary and successor.get("id") == "ota:%s:%d" % [at.scene, next_pc]:
		return next_site.get("offset") == next_pc and next_site.get("record_sha256") == next_hash
	# Five legacy route terminals have a hashed compiled BLOB but retain the stock resolver id.
	if successor.get("id") != "ota-control-" + at.scene or successor.get("resolver") not in ["ota.return_at", "ota.control_at"]:
		return false
	for terminal: Dictionary in successor.get("args", {}).get("sites", []):
		if terminal.get("offset") == next_pc and terminal.get("kind") == "return" \
				and next_proof.get("id") == "ota:%s:%d:terminator" % [at.scene, next_pc]:
			return true
	return false


static func request(ref: Dictionary, step: Dictionary, epoch: String, visit: String) -> Dictionary:
	var at: Dictionary = ref.native_cursor
	var operation := "OTA/%s/%s/%s@%d" % [epoch, visit, at.scene, at.site]
	return {"id": step.id, "command": COMMAND, "native_dispatched": true, "origin": step.origin.duplicate(true),
		"wait": "complete", "args": {"source": "OTA", "scene": at.scene, "coordinate": "TOB_FILE",
			"site": at.site, "physical_slot": SLOT}, "operation_id": operation}


static func completed(ref: Dictionary, pending: Dictionary, receipt: Dictionary, epoch: String, visit: String) -> bool:
	var at: Dictionary = ref.get("native_cursor", {})
	return (not at.is_empty() and pending.get("site") == at.site and pending.get("visit_id") == visit
		and pending.get("operation_id") == receipt.get("operation_id") and receipt.get("epoch") == epoch
		and receipt.get("visit_id") == visit and receipt.get("source") == "OTA" and receipt.get("scene") == at.scene
		and receipt.get("site") == at.site and receipt.get("physical_slot") == SLOT and receipt.get("ok") == true
		and receipt.get("released") == true and receipt.get("loaded_slot_retained") == true
		and receipt.get("status") == "stopped")


static func present(host, ref: Dictionary, action: Dictionary) -> Dictionary:
	var at := cursor(ref, action)
	var args: Dictionary = action.get("args", {})
	if at.is_empty() or action.get("native_dispatched") != true or args.get("source") != "OTA" \
			or args.get("scene") != at.scene or args.get("site") != at.site or args.get("physical_slot") != SLOT:
		return {"ok": false, "status": "ota_shared_voice_exit_wrong_source"}
	var player: AudioStreamPlayer = host._audio.get("voice")
	var fade: Tween = host._sound_fades.get("voice")
	if fade != null and fade.is_valid():
		fade.kill()
	host._sound_fades.erase("voice")
	host._parked_sounds.erase("voice")
	if is_instance_valid(player):
		player.remove_meta("start_frame")
		player.remove_meta("play_on_resume")
		player.stop()
	return host._identity(action, {}).merged({"ok": true, "status": "stopped", "released": true,
		"source": "OTA", "scene": at.scene, "site": at.site, "physical_slot": SLOT, "loaded_slot_retained": true,
		"slot_was_loaded": is_instance_valid(player) and player.stream != null})
