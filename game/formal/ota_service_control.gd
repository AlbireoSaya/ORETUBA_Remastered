extends RefCounted

const Author := preload("res://formal/ota_author_addendum.gd")

const OPENING_PARENT := "50_1"
const OPENING_TOB := "fbe323efd6c0a65e0d670bbf06212823beec96c750979a81a821c0b06a8ee62a"
const STAFF_TOB := "489c344cd7855891a9e67d4b6158d5277fbb8251c5daffd3d2898a72b457747a"
const GALLERY_TOB := "c1ce314e5c778f3a3532de3357b1843581644eb010100db229361e37a99274ae"
const BGM102_START := "c36f1d8a165f562a7f6855a71eed37b6f3f558af3db3b567c3e3946560ae580b"
const BGM_STOP := "1b740bea23ec24dc612cbfd387d959c447b8ce080cff3479fac807de618a1b2f"
const VOICE_STOP := "58cf4b21e6564dd3c1a1fc3a1d3a2004d6ddf7d1a2284ef827b5058972520531"
const MOVIE_KEY := "ota:data.lpk:op.mpg"
const MOVIE_USE := 82041
const RAW_NUL := "6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d"
const ORIGINAL := {
	"50_1": {"tob": OPENING_TOB, "records": {
		31315: "b9588677e1fdea229d5c75823968465e7263869ed03537b082629a4d69914074",
		31442: "9227d5493a2333d2a8e6e75a938675558ccaee74f467af1ed1bdb708672b08f6",
		31468: "efc9677d6e33fc230c2dcc80e792de0468143176bf958ab49d6977f1580833cf",
		31482: "1c479642177f5ac92d7e5b238eae3a9ed32ca84ba0ffac0aae1fe9416c84fb34",
		31611: RAW_NUL,
	}},
	"24_5b": {"tob": STAFF_TOB, "records": {
		10201: VOICE_STOP,
		10308: "918f4d89421f08b305e8257de843d6902028304c2312338aa4e701b1383c4a62",
		10408: BGM102_START,
		10467: "6b6edd58c897170ebbd30124b4fa773b5bcc497150903f80200fbea0154e810c",
		10673: BGM_STOP,
		10698: RAW_NUL,
	}},
	"24_5c": {"tob": "b5fcbb3e526e9784925c3a8fd9e9608bf616823e7352c3f469519b647a24b485", "records": {
		10818: VOICE_STOP,
		10925: RAW_NUL,
	}},
	"54_1": {"tob": "f4ce3251bc3a294a5ba57a5598008efa9c02ae48707ba932f387038ab76e32d5", "records": {
		6018: "dcadb35a6e519ba921a743e73cfd0b7fb56439b18db566d3d3558f18a1a035b5",
		6145: RAW_NUL,
	}},
	"sr": {"tob": GALLERY_TOB, "records": {
		20: BGM102_START,
		79: "549d2679c156568a13998ad89e9e2ed09e7203e5c42d76236fea737505081051",
		265: BGM_STOP,
		290: RAW_NUL,
	}},
}


static func recognizes(ref: Dictionary, step: Dictionary) -> bool:
	return not cursor(ref, step).is_empty()


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	var scene: String = ref.get("scene", "")
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if ref.get("source") != "OTA" or not ORIGINAL.has(scene) or step.get("id") != ref.get("step"):
		return {}
	if ref.step == "ota-control-" + scene and step.get("resolver") == "ota.return_at":
		return _legacy_nul(scene, step)
	if (not site is Dictionary or origin.get("system") != "OTA" or origin.get("source_sha256") != ORIGINAL[scene].tob
			or site.get("coordinate") != "TOB_FILE"):
		return {}
	var pc := int(site.get("offset", -1))
	var id := "ota:%s:%d" % [scene, pc]
	if not ORIGINAL[scene].records.has(pc):
		return {}
	var author_record := _staff_record(scene, pc)
	var known: String = author_record.get("record_sha256", ORIGINAL[scene].records.get(pc, ""))
	if (step.get("id") != id or ref.get("step") != id or known.is_empty()
			or site.get("record_sha256") != known
			or (not author_record.is_empty() and (site.get("opcode") != author_record.opcode
				or origin.get("source_sha256") != author_record.source_sha256))):
		return {}
	return {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE",
		"site": pc, "record_sha256": site.record_sha256}


static func plan(ref: Dictionary, step: Dictionary, context: Dictionary) -> Dictionary:
	var at := cursor(ref, step)
	if at.is_empty():
		return {"kind": "unhandled"}
	if str(context.get("epoch", "")).is_empty() or str(context.get("visit_id", "")).is_empty():
		return _blocked("ota_service_missing_visit")
	var mode: String = context.get("mode", "")
	var flags: Dictionary = context.get("flags", {})
	if at.scene != OPENING_PARENT:
		return _ending(at, step, context, mode, flags)
	if context.get("root") != OPENING_PARENT or mode not in ["ordinary", "gallery"]:
		return _blocked("ota_opening_wrong_parent")
	match int(at.site):
		31315:
			return _request(at, step, context, "ota.service.voice_stop", {"physical_slot": 6})
		31442:
			if int(flags.get("249", 0)) != 1 or not flags.has("267"):
				return _blocked("ota_opening_prefix_or_mode_missing")
			return _next(at, 31482 if int(flags["267"]) == 0 else 31468)
		31468:
			if int(flags.get("267", 0)) == 0:
				return _blocked("ota_opening_explicit_return_wrong_branch")
			return _parent(at, context, true)
		31482:
			if mode != "ordinary" or flags.get("249") != 1 or int(flags.get("267", -1)) != 0:
				return _blocked("ota_opening_movie_wrong_branch")
			return _movie(at, step, context, flags)
		31611:
			if mode != "ordinary" or flags.get("movie_v25") != 1:
				return _blocked("ota_opening_nul_without_child_return")
			return _parent(at, context, false)
	return _blocked("ota_opening_unknown_original_position")


static func finish(ref: Dictionary, step: Dictionary, context: Dictionary, receipt: Dictionary) -> Dictionary:
	var at := cursor(ref, step)
	if at.is_empty():
		return {"kind": "unhandled"}
	var request: Dictionary = context.get("pending_service", {})
	var expected := _operation(at, context)
	if (request.get("operation_id") != expected or request.get("site") != at.site
			or receipt.get("operation_id") != expected or receipt.get("epoch") != context.get("epoch")
			or receipt.get("visit_id") != context.get("visit_id") or receipt.get("ok") != true
			or receipt.get("released") != true):
		return _blocked("ota_service_stale_or_still_busy")
	match int(at.site):
		31315, 10201, 10818, 6018:
			if (receipt.get("status") != "stopped" or receipt.get("physical_slot") != 6
					or receipt.get("loaded_slot_retained") != true):
				return _blocked("ota_shared_voice_not_retired")
			match int(at.site):
				31315: return _next(at, 31442, {"249": 1})
				10201: return _next(at, 10308)
				10818: return _next(at, 10925)
				6018: return _next(at, 6145, {"253": 1})
		20, 10408:
			var use := 79718 if at.scene == "24_5b" else 84455
			if receipt.get("status") not in ["playing", "retained"] or receipt.get("use_id") != use:
				return _blocked("ota_staff_original_bgm_start_unconfirmed")
			return _next(at, 10433 if at.scene == "24_5b" else int(_staff_record(at.scene, at.site).get("end", 45)))
		265, 10673:
			if receipt.get("status") != "stopped" or receipt.get("bgm_only") != true:
				return _blocked("ota_staff_parent_bgm_stop_unconfirmed")
			return _next(at, int(_staff_record(at.scene, at.site).get("end", 10698 if at.scene == "24_5b" else 290)))
		31482:
			if not _video_released(receipt, request.get("seen") == true):
				return _blocked("ota_opening_child_return_unconfirmed")
			return _next(at, 31611, {"movie_v25": 1})
		10467, 79:
			if not _staff_released(at, receipt):
				return _blocked("ota_staff_child_return_unconfirmed")
			var next := _staff_resume(at)
			if at.scene == "24_5b":
				var authored := Author.staff()
				var value := int(authored.get("ordinary", {}).get("write_G26", 1))
				return _next(at, next, {"26": value})
			return _next(at, next)
	return _blocked("ota_service_unexpected_receipt")


static func _ending(at: Dictionary, step: Dictionary, context: Dictionary, mode: String, flags: Dictionary) -> Dictionary:
	var scene: String = at.scene
	var staff_route := scene in ["24_5b", "24_5c"]
	if staff_route and (mode != "ordinary" or context.get("root") != "24_1a"):
		return _blocked("ota_finale_wrong_parent")
	if scene == "sr" and (mode != "gallery" or context.get("root") != "sr" or int(flags.get("26", 0)) == 0):
		return _blocked("ota_staff_gallery_parent_missing")
	if scene == "54_1" and (mode not in ["ordinary", "gallery"] or context.get("root") != "54_1"):
		return _blocked("ota_extra_epilogue_parent_missing")
	match int(at.site):
		10201, 10818, 6018:
			return _request(at, step, context, "ota.service.voice_stop", {"physical_slot": 6})
		10308:
			return _next(at, 10408 if int(flags.get("26", 0)) == 0 else 10698)
		20, 10408:
			return _request(at, step, context, "ota.service.staff_bgm", {
				"use_id": 79718 if scene == "24_5b" else 84455,
				"track": 102, "mode": 0, "data_field": "staff" if scene == "24_5b" else "gallery"})
		10467, 79:
			return _staff(at, step, context, mode, flags)
		10673, 265:
			return _request(at, step, context, "ota.service.staff_bgm", {"track": 0, "mode": 1})
		10698, 10925, 290, 6145:
			return _parent(at, context, false)
	return _blocked("ota_ending_unknown_original_position")


static func gallery_staff_entry(call: Dictionary, flags: Dictionary) -> Dictionary:
	if (call.get("source") != "OTA" or call.get("scene") != "gallery" or call.get("event") != 22
			or call.get("tab") != 2 or int(flags.get("26", 0)) == 0):
		return _blocked("ota_staff_gallery_not_unlocked_or_selected")
	return {"kind": "gallery_entry", "root": "sr", "scene": "sr", "next_site": 20,
		"main_call_site": 2112, "mode": "gallery", "write_flags": {"282": 1, "283": "SR"}}


static func _legacy_nul(scene: String, step: Dictionary) -> Dictionary:
	var args: Dictionary = step.get("args", {})
	var rows: Array = args.get("sites", [])
	if args.get("original_sha256") != ORIGINAL[scene].tob or rows.size() != 1:
		return {}
	var row: Dictionary = rows[0]
	var pc := int(row.get("offset", -1))
	var authored := _staff_record(scene, pc)
	if Author.active() and scene == "sr" and (authored.is_empty() or authored.get("record_sha256") != RAW_NUL \
			or step.get("id") != Author.staff().get("gallery", {}).get("return_step")):
		return {}
	if (ORIGINAL[scene].records.get(pc) != RAW_NUL or row.get("rule") != "physical_nul"
			or row.get("source_record", {}).get("raw_sha256") != RAW_NUL):
		return {}
	return {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE", "site": pc, "record_sha256": RAW_NUL}


static func _movie(at: Dictionary, step: Dictionary, context: Dictionary, flags: Dictionary) -> Dictionary:
	var engine: Variant = context.get("app_playback_enabled")
	var config: Variant = context.get("config_movie_enabled")
	if not engine is bool or not config is bool:
		return _blocked("ota_opening_original_playback_queries_unbound")
	if not engine or not config:
		return _next(at, 31611, {"movie_v25": 1}).merged({"outcome": "setting_off",
			"app_playback_enabled": engine, "config_movie_enabled": config, "child_ret": 3064})
	var seen := int(flags.get("movie_v25", 0)) != 0
	var operation := _request(at, step, context, "movie.start", {
		"ota_movieplay": true, "completion_site": 31611, "child_ret": 3064, "embedded_audio": true,
		"seen": seen, "allow_first_escape": true, "allow_player_skip": false,
		"skip_inputs": ["escape", "confirm", "cancel", "auto", "skip"],
		"allow_cancel": false})
	operation.action["media"] = {"source": "OTA", "scene": OPENING_PARENT, "asset_key": MOVIE_KEY,
		"use_id": MOVIE_USE, "original_site": {"source": "OTA", "scene": OPENING_PARENT,
			"coordinate": "TOB_FILE", "site": 31482}}
	operation.pending["seen"] = seen
	return operation


static func _staff(at: Dictionary, step: Dictionary, context: Dictionary, mode: String, flags: Dictionary) -> Dictionary:
	var story: bool = at.scene == "24_5b"
	if story and (mode != "ordinary" or context.get("root") != "24_1a" or int(flags.get("26", 0)) != 0):
		return _blocked("ota_staff_story_first_visit_gate")
	if not story and (mode != "gallery" or context.get("root") != "sr"):
		return _blocked("ota_staff_gallery_parent_missing")
	return _request(at, step, context, "control.service", {"service": "ota-native-staff-roll",
		"mode": mode, "resource": "SYS/SR.DAT", "data_field": "staff" if story else "gallery",
		"return_site": _staff_resume(at), "allow_first_escape": true, "allow_player_skip": false,
		"reuse_parent_bgm": true, "reuse_parent_background": true})


static func _staff_released(at: Dictionary, receipt: Dictionary) -> bool:
	if (receipt.get("source") != "OTA" or receipt.get("scene") != at.scene
			or receipt.get("coordinate") != "TOB_FILE" or receipt.get("site") != at.site
			or receipt.get("child_returned_to_current_parent") != true or receipt.get("busy") != false):
		return false
	match receipt.get("outcome"):
		"natural":
			return (receipt.get("load_result") == "object" and receipt.get("start_result") == 1
				and receipt.get("render_task_released") == true and receipt.get("input_intent") == null)
		"allowed_first_escape":
			return (receipt.get("load_result") == "object" and receipt.get("start_result") == 1
				and receipt.get("render_task_released") == true and receipt.get("input_retired") == true
				and receipt.get("input_intent") == "original_first_escape" and receipt.get("input_phase") == "scrolling"
				and receipt.get("key_scan") == 1 and receipt.get("key_edge") == "down" and receipt.get("repeated") == false)
		"native_missing_resource_return":
			return (receipt.get("original_load_requested") == true and receipt.get("load_result") == "null"
				and receipt.has("start_result") and receipt.get("start_result") == null)
		"native_loaded_start_return_zero":
			return (receipt.get("original_load_requested") == true and receipt.get("load_result") == "object"
				and receipt.get("original_start_requested") == true and receipt.get("start_result") == 0)
	return false


static func _video_released(receipt: Dictionary, seen: bool) -> bool:
	if (int(receipt.get("use_id", -1)) != MOVIE_USE or receipt.get("asset_key") != MOVIE_KEY
			or receipt.get("original_cleanup_completed") != true or receipt.get("input_released") != true
			or receipt.get("did_attempt_open") != true):
		return false
	match receipt.get("state"):
		"ended":
			return receipt.get("status") == "natural" and receipt.get("did_start") == true
		"cancelled":
			return receipt.get("status") == "allowed_cancel" and receipt.get("did_start") == true \
				and (receipt.get("cancel_input") == "escape" or
					(seen and receipt.get("cancel_input") in ["repeat", "auto", "skip"]))
		"native_open_error":
			return receipt.get("status") == "native_open_error" and receipt.get("did_start") == false
	return false


static func _parent(at: Dictionary, context: Dictionary, clear_cursor: bool) -> Dictionary:
	if not context.get("subcalls") is Array or not context.subcalls.is_empty():
		return _blocked("ota_top_return_has_child_stack")
	var gallery: bool = context.mode == "gallery"
	if at.scene == "sr" and Author.active():
		var returned: Dictionary = Author.staff().get("gallery", {}).get("return", {})
		if returned.get("coordinate") != "SOB_CODE" or returned.get("scene") != "main" or returned.get("status") != 0:
			return _blocked("ota_staff_author_parent_unbound")
		return {"kind": "parent_return", "observed": at, "owner": "MAIN", "status": returned.status,
			"parent_site": returned.offset, "destination": "gallery", "clear_cursor": clear_cursor}
	return {"kind": "parent_return", "observed": at, "owner": "MAIN", "status": 0,
		"parent_site": 1904 if gallery else 3492, "destination": "gallery" if gallery else "title",
		"clear_cursor": clear_cursor}


static func _request(at: Dictionary, step: Dictionary, context: Dictionary, command: String, args: Dictionary) -> Dictionary:
	var operation := _operation(at, context)
	var payload := {"source": "OTA", "scene": at.scene, "coordinate": at.coordinate, "site": at.site,
		"operation_id": operation}.merged(args)
	var action := {"id": step.id, "command": command, "args": payload, "wait": "complete",
		"native_dispatched": true, "origin": step.origin.duplicate(true)}
	return {"kind": "wait", "observed": at, "operation_id": operation, "action": action,
		"pending": {"operation_id": operation, "site": at.site}}


static func _operation(at: Dictionary, context: Dictionary) -> String:
	return "OTA/%s/%s/%s@%d" % [context.get("epoch", ""), context.get("visit_id", ""), at.scene, at.site]


static func _next(at: Dictionary, next_site: int, writes := {}) -> Dictionary:
	var aliases := {"sr": 290, "24_5c": 10925, "54_1": 6145}
	var next_steps := ["ota:%s:%d" % [at.scene, next_site]]
	if aliases.get(at.scene, -1) == next_site:
		var alias: String = "ota-control-" + at.scene
		if at.scene == "sr" and Author.active():
			alias = Author.staff().get("gallery", {}).get("return_step", "")
		next_steps.append(alias)
	return {"kind": "next", "observed": at, "next_site": next_site, "write_flags": writes,
		"next_steps": next_steps}


static func _staff_resume(at: Dictionary) -> int:
	return int(_staff_record(at.scene, at.site).get("end", 10673 if at.scene == "24_5b" else 265))


static func _staff_record(scene: String, pc: int) -> Dictionary:
	if not Author.active() or scene not in ["24_5b", "sr"]:
		return {}
	var staff := Author.staff()
	var story: Dictionary = staff.get("ordinary", {})
	var rows: Array = staff.get("original_order", []) if scene == "sr" else [
		story.get("call", {}), story.get("return_to", {}), story.get("tail", {})]
	for row: Dictionary in rows:
		if row.get("scene") == scene and row.get("coordinate") == "TOB_FILE" and row.get("offset") == pc:
			return row
	return {}


static func _blocked(reason: String) -> Dictionary:
	return {"kind": "blocked", "reason": reason}
