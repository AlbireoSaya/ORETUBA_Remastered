extends RefCounted
## The six original replay-only op113 calls act on the message layer.

const Gallery := preload("ota_gallery_entry.gd")
const RECORD := "d24a5c8ac18da08f07dc9b897909ded22be466e92f49eb34448c0079f82fb764"
const ORIGINAL_RECEIPT := "bf250b9050cd5a37c4d56b3b4ceb3f64c62d7cc30cfaf892d63aaaeee068bf8b"
const ROWS := {
	"sc_04": [13153, "2c8602bcbbf188f1667246fcb27db431fc6c20d20b258246841b4167ff795712"],
	"sc_06": [21595, "260656e67f0c78dbfa711fbcab8e529429638d8c1d19b8440a1d482ed8cedfed"],
	"sc_07": [9825, "ffcfe85d4537e3621484093ae7f089113c2e4fc77a52bc98514440f99197088c"],
	"sc_08": [10791, "1aeb3bae998d16300d37004df261c44f39d6ee084f51e86d70cebadaaf2ffb9f"],
	"sc_09": [14178, "6069776f251c710cc90aba6dceb9e9d442672efea7cae5508558054817b037a7"],
	"sc_10": [21409, "3e2fa2c124ac550b7979b885a1311b493524d31c0a593c46a25eda80106533c5"],
}
const DURATION_MS := 750
const COMMAND := "ota.gallery_message_fade"


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	var scene: String = ref.get("scene", "")
	var known: Array = ROWS.get(scene, [])
	if known.is_empty() or ref.get("source") != "OTA" or step.get("kind") != "action" \
			or step.get("command") != "ota.native_graph.unimplemented":
		return {}
	var id := "ota:%s:%d" % [scene, known[0]]
	var origin: Dictionary = step.get("origin", {})
	var raw: Dictionary = origin.get("site", {})
	if ref.get("step") != id or step.get("id") != id or origin.get("system") != "OTA" \
			or origin.get("source_sha256") != known[1] or raw.get("coordinate") != "TOB_FILE" \
			or raw.get("offset") != known[0] or raw.get("opcode") != 113 or raw.get("record_sha256") != RECORD:
		return {}
	return {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE", "site": known[0], "record_sha256": RECORD}


static func recognizes(ref: Dictionary, step: Dictionary) -> bool:
	return not cursor(ref, step).is_empty()


static func plan(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var source := cursor(ref, step)
	if source.is_empty() or ref.get("native_cursor") != source or not Gallery.active_replay(ref, local, epoch, visit):
		return {"kind": "blocked", "reason": "ota_gallery_message_fade_wrong_source_or_visit"}
	if not _shape(step.get("args", {}), source.site):
		return {"kind": "blocked", "reason": "ota_gallery_message_fade_wrong_parameters"}
	var operation := "OTA/%s/%s/%s@%s/op113" % [epoch, visit, source.scene, source.site]
	var action := {
		"id": step.id, "kind": "action", "command": COMMAND, "wait": "complete",
		"origin": step.origin, "operation_id": operation, "epoch": epoch, "visit_id": visit,
		"args": {"visible": false, "message_visible": true, "duration_ms": DURATION_MS,
			"allow_early_input": true, "owner": "ota-gallery-message-window"}
	}
	return {"kind": "wait", "operation_id": operation, "action": action, "observed": source}


static func complete(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String,
		receipt: Dictionary) -> Dictionary:
	var expected := plan(ref, step, local, epoch, visit)
	if expected.kind != "wait" or receipt.get("ok") != true or receipt.get("released") != true \
			or receipt.get("operation_id") != expected.operation_id or receipt.get("epoch") != epoch \
			or receipt.get("visit_id") != visit or receipt.get("site") != expected.observed.site \
			or receipt.get("window_hidden") != true:
		return {"kind": "blocked", "reason": "ota_gallery_message_fade_receipt_mismatch"}
	match receipt.get("status"):
		"natural":
			if receipt.get("elapsed_ms", -1) < DURATION_MS:
				return {"kind": "blocked", "reason": "ota_gallery_message_fade_early_without_input"}
		"early_input":
			if receipt.get("input") not in ["primary", "enter", "fast_forward"] \
					or receipt.get("input_owned") != true:
				return {"kind": "blocked", "reason": "ota_gallery_message_fade_input_unowned"}
		"fast_entry":
			if receipt.get("initial_fast") != true:
				return {"kind": "blocked", "reason": "ota_gallery_message_fade_fast_entry_unconfirmed"}
		_:
			return {"kind": "blocked", "reason": "ota_gallery_message_fade_unreleased"}
	return {"kind": "next", "next_site": expected.observed.site + 29, "observed": expected.observed}


static func _shape(args: Dictionary, site: int) -> bool:
	var guard: Dictionary = args.get("guard", {})
	var p: Array = args.get("parameters", [])
	var performance: Dictionary = args.get("performance", {}).get("message_window_request", {})
	var next: Dictionary = args.get("next", {}).get("lexical", {})
	if args.get("rule") != "tob.113" or guard.get("kind") != "always" or guard.get("value") != 1 \
			or not args.get("resources", []).is_empty() or p.size() != 3 \
			or performance.get("visible") != false or performance.get("waits_for_fade") != true \
			or performance.get("duration_ms") != DURATION_MS or performance.get("allow_early_input") != true \
			or next.get("offset") != site + 29 or next.get("kind") != "tob_record" or next.get("opcode") != 115:
		return false
	return _parameter(p[0], 1, 0, 0) and _parameter(p[1], 1, 0, DURATION_MS) and _parameter(p[2], 2, -1, 1)


static func _parameter(value: Dictionary, tag: int, selector: int, signed: int) -> bool:
	return value.get("kind") == "integer" and value.get("tag") == tag and value.get("selector") == selector \
		and value.get("signed") == signed
