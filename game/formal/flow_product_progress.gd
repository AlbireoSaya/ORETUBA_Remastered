extends RefCounted

const BANK := "flow_good_end_returns_v1"
const TRAIL := "flow_ot_end_trail_v1"
const ROUTES := ["asuka", "kyo", "hiyoko", "naru", "kobato", "misaki"]
const ENTRIES := {
	"OTA:11_1a": "asuka",
	"NP:np-v101-bgi1539:data01100.arc:start_oretuba": "asuka",
	"NP:np-v101-bgi1539:data01100.arc:a01_a0": "asuka",
	"OTA:61_2a": "kyo",
	"OTA:12_1a": "hiyoko",
	"OTA:13_1a": "naru",
	"OTA:14_1a": "kobato",
	"OTA:21_1a": "misaki",
}
const TERMINALS := {
	"s01_19a.sob": "ot-3201:s01_19a.sob:close",
	"s02_17a.sob": "ot-3201:s02_17a.sob:close",
	"s03_23a.sob": "ot-3201:s03_23a.sob:close",
	"s03_24.sob": "ot-3201:s03_24.sob:return",
	"s04_29a.sob": "ot-3206:s04_29a.sob:return",
}
const OT_PATHS := {
	"asuka": ["s01_16a.sob", "s01_19a.sob"],
	"kyo": ["s01_18a.sob", "s01_19a.sob"],
	"hiyoko": ["s02_16a.sob", "s02_17a.sob"],
	"naru": ["s03_22a.sob", "s03_23a.sob"],
	"kobato": ["s04_28b.sob", "s04_29a.sob"],
}
const PROOF_FLAGS := {
	"asuka": ["1", "478", "479", "5"],
	# OT:s01_17a.sob resumes with 480 on both the normal and skipped paths.
	# 7:1 only records a fully watched credits film. The 18a -> 19a receipt proves the route.
	"kyo": ["1", "480"],
	"hiyoko": ["2", "563", "565"],
	"naru": ["3", "678", "680"],
	"kobato": ["1", "2", "3", "4", "755"],
}
const MISAKI_END_SCENE := "M09_02"
const MISAKI_LAST_LINE := "line-20"
const MISAKI_END := "host-otv.misaki_empty_stack_end"


static func has_return(heroine: String, profile: Dictionary) -> bool:
	var bank: Variant = profile.get(BANK)
	return heroine in ROUTES and bank is Dictionary and bank.get(heroine) is bool and bank[heroine]


static func terminal_heroine(reference: Dictionary, ot: Dictionary, epoch: String, visit: String) -> String:
	var scene: String = reference.get("scene", "")
	if reference.get("source") != "OT" or not TERMINALS.has(scene) or TERMINALS[scene] != reference.get("step"):
		return ""
	var trail: Dictionary = ot.get(TRAIL, {})
	if _bound_trail(trail, scene, epoch, visit):
		return _route_from_trail(trail.scenes)
	match scene:
		"s02_17a.sob": return "hiyoko"
		"s03_23a.sob": return "naru"
		"s04_29a.sob": return "kobato"
	# Shared closes have no heroine identity if the incoming route is missing.
	return ""


static func allows(page_id: String, profile: Dictionary) -> bool:
	return has_return(ENTRIES.get(page_id, page_id), profile)


static func merged_bank(current: Dictionary, archived: Dictionary) -> Dictionary:
	var result := {}
	for route: String in ROUTES:
		if has_return(route, current) or has_return(route, archived):
			result[route] = true
	return result


static func restore_legacy(profile: Dictionary, provenance: Dictionary = {}) -> Dictionary:
	var result := profile.duplicate(true)
	var bank := merged_bank(result, {})
	var history: Variant = provenance.get("history")
	if not bank.has("misaki") and _finished_misaki_bank(profile) and profile.get("otv_misaki_movie_viewed") == true \
			and _has_misaki_final_bookmark(history):
		bank["misaki"] = true
	var attestation: Variant = provenance.get("verified_legacy_attestation")
	if attestation is Dictionary and _checked_attestation(profile, provenance.get("custody", {}), attestation):
		for route: String in attestation["routes"]:
			bank[route] = true
	_store_bank(result, bank)
	return result


static func accept_return(profile: Dictionary, runtime: Dictionary, event: Dictionary) -> Dictionary:
	if runtime.get("product_id") != "main" or runtime.get("replay") != false:
		return {}
	var plan: Dictionary = event.get("plan", {})
	var receipt: Dictionary = event.get("receipt", {})
	if plan.get("kind") != "end" or receipt.get("ok") != true or not _same_visit(runtime, receipt):
		return {}
	var reference: Dictionary = runtime.get("reference", {})
	var route := ""
	match reference.get("source"):
		"OT":
			route = _accepted_ot_route(runtime, event)
		"OTV":
			if _accepted_misaki_return(profile, runtime, event):
				route = "misaki"
	if route.is_empty() or has_return(route, profile):
		return {}
	var updated := profile.duplicate(true)
	var bank := merged_bank(updated, {})
	bank[route] = true
	_store_bank(updated, bank)
	return updated


static func trail_after_transition(previous: Dictionary, target: Dictionary, epoch: String,
		from_visit: String, to_visit: String, evidence: Dictionary) -> Dictionary:
	if previous.get("source") != "OT" or target.get("source") != "OT" or epoch.is_empty() \
			or not _next_visit(from_visit, to_visit):
		return {}
	var from_scene: String = previous.get("scene", "")
	var to_scene: String = target.get("scene", "")
	var scenes := [from_scene, to_scene]
	if to_scene == "s03_24.sob" and _bound_trail(evidence, from_scene, epoch, from_visit) \
			and previous.get("step") == TERMINALS.get(from_scene) and evidence["scenes"].size() == 2:
		scenes = [evidence["scenes"][0], from_scene, to_scene]
	return _make_trail(scenes, epoch, to_visit)


static func trail_from_bookmark(bookmark: Dictionary, history: Variant, current_epoch: String) -> Dictionary:
	var reference: Dictionary = bookmark.get("reference", {})
	var scene: String = reference.get("scene", "")
	if bookmark.get("product_id") != "main" or reference.get("source") != "OT" \
			or not TERMINALS.has(scene) or bookmark.get("event", {}).get("kind") != "line" \
			or not history is Object or current_epoch.is_empty():
		return {}
	var epoch: String = bookmark.get("epoch", "")
	var visit: String = bookmark.get("visit_id", "")
	var step: String = reference.get("step", "")
	if not _ordinary_ot_parent(bookmark.get("state", {}).get("ot", {}), epoch):
		return {}
	var saved: Dictionary = bookmark.get("state", {}).get("ot", {}).get(TRAIL, {})
	if _bound_trail(saved, scene, epoch, visit):
		return _make_trail(saved["scenes"], current_epoch, visit)
	var rows: Dictionary = history.get("_rows")
	var order: Array = history.get("_order")
	var key := JSON.stringify([epoch, visit, "OT:" + scene, step])
	var start: Variant = rows.get(key)
	if not start is int or start < 0 or start >= order.size() or order[start] != key \
			or not history.has_method("read_confirmed_line_bookmark"):
		return {}
	var origin: Dictionary = history.call("read_confirmed_line_bookmark", key)
	var runtime: Dictionary = origin.get("runtime", {})
	if runtime.get("epoch") != epoch or runtime.get("visit_id") != visit \
			or runtime.get("reference", {}).get("step") != step:
		return {}
	var scenes: Array = [scene]
	var next := visit
	for index: int in range(start - 1, -1, -1):
		var anchor: Variant = JSON.parse_string(order[index])
		if not anchor is Array or anchor.size() != 4 or anchor[0] != epoch \
				or not anchor[2] is String or not anchor[2].begins_with("OT:") or not anchor[1] is String:
			break
		if anchor[1] == next:
			continue
		if not _next_visit(anchor[1], next):
			break
		next = anchor[1]
		scenes.push_front(anchor[2].trim_prefix("OT:"))
		var result := _make_trail(scenes, current_epoch, visit)
		if not result.is_empty():
			return result
		if scenes.size() >= 3:
			break
	return {}


static func _accepted_ot_route(runtime: Dictionary, event: Dictionary) -> String:
	var reference: Dictionary = runtime["reference"]
	var scene: String = reference.get("scene", "")
	var step: String = reference.get("step", "")
	if not TERMINALS.has(scene) or TERMINALS[scene] != step:
		return ""
	var plan: Dictionary = event["plan"]
	var receipt: Dictionary = event["receipt"]
	var action: Dictionary = event.get("action", {})
	var args: Dictionary = action.get("args", {})
	var ot: Dictionary = runtime.get("state", {}).get("ot", {})
	var pending: Dictionary = ot.get("pending", {})
	var operation := "%s/%s/%s/ot-main-reset" % [runtime["epoch"], runtime["visit_id"], step]
	var title: Dictionary = plan.get("title_plan", {})
	if action.get("command") != "control.service" or args.get("service") != "ot-main-reset" \
			or args.get("source") != "OT" or args.get("scene") != "main.sob" \
			or args.get("resume") != 1984 or args.get("reset_resume") != 128 \
			or receipt.get("state") != "ended" or receipt.get("did_start") != true or receipt.get("released") != true \
			or receipt.get("operation_id") != operation or pending.get("operation_id") != operation \
			or pending.get("phase") != "ot-main-reset" or pending.get("source") != "OT" \
			or pending.get("scene") != scene or pending.get("step") != step or not _same_visit(runtime, pending) \
			or not _ordinary_ot_parent(ot, runtime["epoch"]) \
			or pending.get("parent_frame_id") != ot["parent"].get("stack_frame_id") \
			or not plan.get("state", {}).get("ot", {}).get("parent", {"missing": true}).is_empty() \
			or title.get("source", "OT") != "OT" or not _original_title(title):
		return ""
	var evidence: Dictionary = ot.get(TRAIL, {})
	if not _bound_trail(evidence, scene, runtime["epoch"], runtime["visit_id"]):
		return ""
	var route := _route_from_trail(evidence["scenes"])
	var flags: Dictionary = ot.get("flags", {})
	for flag: String in PROOF_FLAGS[route]:
		if not flags.get(flag) is int or flags[flag] != 1:
			return ""
	return route


static func _accepted_misaki_return(profile: Dictionary, runtime: Dictionary, event: Dictionary) -> bool:
	var reference: Dictionary = runtime["reference"]
	var receipt: Dictionary = event["receipt"]
	var action: Dictionary = event.get("action", {})
	var side: Dictionary = runtime.get("state", {}).get("side", {}).get("OTV", {})
	return reference.get("scene") == MISAKI_END_SCENE and reference.get("step") == MISAKI_END \
		and runtime.get("otv_source_route") == true and side.get("movie_returned") == true \
		and action.get("command") == "system.persist_profile" and action.get("args", {}).get("source") == "OTV" \
		and action.get("args", {}).get("save_mode") == 8 and action.get("args", {}).get("title_mode") == 0 \
		and receipt.get("status") in ["persisted", "natural"] and _finished_misaki_bank(profile)


static func _has_misaki_final_bookmark(history: Variant) -> bool:
	if not history is Object or not history.has_method("read_confirmed_line_bookmark"):
		return false
	var order: Array = history.get("_order")
	for index: int in range(order.size() - 1, -1, -1):
		var key: String = order[index]
		if not key.ends_with(',"OTV:M09_02","line-20"]'):
			continue
		var bookmark: Dictionary = history.call("read_confirmed_line_bookmark", key)
		var runtime: Dictionary = bookmark.get("runtime", {})
		var reference: Dictionary = runtime.get("reference", {})
		if runtime.get("product_id") == "main" and reference.get("source") == "OTV" \
				and reference.get("scene") == MISAKI_END_SCENE and reference.get("step") == MISAKI_LAST_LINE \
				and runtime.get("state", {}).get("side", {}).get("OTV", {}).get("movie_returned") == true:
			return true
	return false


static func _finished_misaki_bank(profile: Dictionary) -> bool:
	var bank: Variant = profile.get("otv_read_bank")
	if profile.get("otv_misaki_clear") != true or not bank is Dictionary:
		return false
	for chapter: int in range(418, 445):
		var value: Variant = bank.get(str(chapter))
		if not value is int or value != 1:
			return false
	return true


static func _ordinary_ot_parent(ot: Dictionary, epoch: String) -> bool:
	var parent: Dictionary = ot.get("parent", {})
	var flags: Dictionary = ot.get("flags", {})
	return not epoch.is_empty() and parent.get("source") == "OT" and parent.get("scene") == "main.sob" \
		and parent.get("offset") == 1984 and parent.get("epoch") == epoch \
		and parent.get("stack_frame_id") is String and not parent["stack_frame_id"].is_empty() \
		and flags.get("892") is int and flags["892"] == 0


static func _original_title(title: Dictionary) -> bool:
	return (title.get("scene") == "title.sob" and title.get("h0") == 680) \
		or (title.get("scene") == "title2.sob" and title.get("h0") == 624)


static func _same_visit(runtime: Dictionary, witness: Dictionary) -> bool:
	return runtime.get("epoch") is String and not runtime["epoch"].is_empty() \
		and runtime.get("visit_id") is String and not runtime["visit_id"].is_empty() \
		and witness.get("epoch") == runtime["epoch"] and witness.get("visit_id") == runtime["visit_id"]


static func _route_from_trail(scenes: Array) -> String:
	for route: String in OT_PATHS:
		var path: Array = OT_PATHS[route]
		if scenes == path or (route != "kobato" and scenes == path + ["s03_24.sob"]):
			return route
	return ""


static func _make_trail(scenes: Array, epoch: String, visit: String) -> Dictionary:
	if _route_from_trail(scenes).is_empty():
		return {}
	return {"epoch": epoch, "visit_id": visit, "scenes": scenes.duplicate()}


static func _bound_trail(evidence: Dictionary, scene: String, epoch: String, visit: String) -> bool:
	var scenes: Variant = evidence.get("scenes")
	return evidence.get("epoch") == epoch and evidence.get("visit_id") == visit \
		and scenes is Array and not _route_from_trail(scenes).is_empty() and scenes.back() == scene


static func _next_visit(previous: String, next: String) -> bool:
	return previous.is_valid_int() and next.is_valid_int() and int(previous) > 0 and int(next) == int(previous) + 1


static func _checked_attestation(profile: Dictionary, custody: Variant, attestation: Dictionary) -> bool:
	if not custody is Dictionary or attestation.get("schema") != "flow-legacy-return-attestation/1" \
			or attestation.get("kind") != "independently_verified_original_title" \
			or attestation.get("custody") != custody or not custody.get("bytes") is int or custody["bytes"] <= 0 \
			or not custody.get("sha256") is PackedByteArray or custody["sha256"].size() != 32:
		return false
	var routes: Variant = attestation.get("routes")
	if not routes is Array or routes.is_empty():
		return false
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(var_to_bytes(profile)) != OK \
			or hash.finish().hex_encode() != attestation.get("progress_sha256"):
		return false
	for route: Variant in routes:
		if not route is String or not OT_PATHS.has(route):
			return false
	return true


static func _store_bank(profile: Dictionary, bank: Dictionary) -> void:
	if bank.is_empty():
		profile.erase(BANK)
	else:
		profile[BANK] = bank
