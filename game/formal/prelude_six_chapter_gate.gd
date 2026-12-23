extends RefCounted

const Bookmark := preload("res://formal/prelude_chapter_bookmark.gd")
const Routes := preload("res://formal/prelude_chapter_routes.gd")
const CONTRACT_SHA := "d9e9fe188f9399a93107265222260fc880ead04ec4ff21df668f2324d132eb95"
const RET_SHA := "67abdd721024f0ff4e0b3f4c2fc13bc5bad42d0b7851d456d88d203d15aaa450"
const CLEANUP_SHA := "a68772f92f49c77f125f035a7984b54950e202d414b05068930d0d6d37c5112a"
const P04_MOTION_SHA := "36ce5c802d60458fe0a5700af60c4bd1e16eafe9cb3162499e2af00b81ccfe1f"
const CHECKPOINT := "prelude-chapter-checkpoint/1"
const CHECKPOINT_MOTION := "prelude-chapter-checkpoint/2"

var _contract := {}


func bind(root: String) -> bool:
	_contract.clear()
	var path := root.path_join("prelude-six-main-entries-r02.json")
	if FileAccess.get_sha256(path) != CONTRACT_SHA:
		return false
	var value: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not value is Dictionary or value.get("schema") != "prelude-six-main-entries/1" or value.get("chapters", []).size() != 6:
		return false
	_contract = value
	return true


func items() -> Array:
	return _contract.get("chapters", []).duplicate(true)


func entry(index: int) -> Dictionary:
	return _contract.chapters[index].duplicate(true) if index in range(items().size()) else {}


func prologue(step: Dictionary, context: Dictionary, routes, frame: Dictionary) -> Dictionary:
	var scene: Dictionary = _contract.get("bounded_first_page_setup", {}).get(context.scene, {})
	var site: Dictionary = scene.get("sites", {}).get(step.id, {})
	if (site.is_empty() or scene.get("source_sha256") != context.source_sha256
			or site.pc != context.pc or site.raw_sha256 != context.raw_sha256
			or not Routes.owns_chapter(frame, context)):
		return {}
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	if Routes.code_sha(source, int(site.pc), int(site.end)) != site.raw_sha256:
		return {}
	match site.mode:
		"typed_operands":
			if Routes.code_sha(source, int(site.pc), int(site.operand_end)) != site.operand_span_sha256:
				return {}
		"global_gate":
			if Routes.code_sha(source, 56, 96) != site.compare_bytes_sha256:
				return {}
	return site


static func wait_origin(step: Dictionary) -> Dictionary:
	var args: Dictionary = step.get("args", {})
	if args.has("actual_wait_receipt"):
		return args.actual_wait_receipt.source_wait
	return args.get("origin", {})


static func body(step: Dictionary) -> Dictionary:
	var original: Dictionary = step.get("prelude_source", {})
	if original.get("text") is Dictionary:
		return original
	if original.get("kind") == "line" and original.get("display") is Dictionary and original.get("wait") is Dictionary:
		return {"kind": "line", "pc": int(original.display.pc), "text": original, "wait_policy": original.wait_policy}
	return {}


func return_from_wait(step: Dictionary, context: Dictionary, frame: Dictionary,
		wait: Dictionary, routes, main: PackedByteArray) -> bool:
	if (not Routes.owns_chapter(frame, context) or context.raw_sha256 != RET_SHA
			or wait.get("epoch") != context.epoch or wait.get("visit_id") != context.visit_id
			or wait.get("result") != 1 or wait.get("scene") != context.scene or wait.get("return_pc") != context.pc
			or Routes.digest(main) != _contract.get("main_sha256")
			or Routes.code_sha(main, 2492, 2500) != CLEANUP_SHA):
		return false
	var args: Dictionary = step.get("args", {})
	var synthetic_source_return: bool = args.get("return_kind") == "native_wait_nonzero_early_return"
	var raw_source_return: bool = step.get("resolver") in ["prelude.source_return", "prelude.native_source_return"]
	if not (synthetic_source_return or raw_source_return):
		return false
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	return Routes.code_sha(source, int(context.pc), int(context.pc) + 4) == RET_SHA


static func p04_motion_eligible(context: Dictionary, stage_row: Dictionary, stage) -> bool:
	if (context.scene != "p04_01a.sob" or context.pc != 964 or stage_row.get("raw_span_sha256") != P04_MOTION_SHA
			or stage_row.get("method") != "actor_motion" or stage_row.args.motion != "_ _ _"
			or stage_row.args.duration_ms != 300 or stage_row.args.slot != 1 or stage_row.args.group != 0
			or not stage.transition.is_empty() or not stage.quake.is_empty()):
		return false
	var actor: Dictionary = stage.pages[stage.front].actors.get(1, {})
	var key: String = stage._motion_key(stage.front, 1)
	return actor.get("asset_key") == "Prelude:CHR.LPK/eri03f.elg" and actor.get("texture") is Texture2D \
		and not stage.motions.has(key) and not stage.actor_zooms.has(key)


static func is_checkpoint(payload: Dictionary) -> bool:
	return (payload.get("schema") in [CHECKPOINT, CHECKPOINT_MOTION]
		and (not payload.has("interlude_native_title_cycle") or payload.interlude_native_title_cycle is bool))


func validate_checkpoint(payload: Dictionary, selected: Dictionary, step: Dictionary) -> bool:
	if (not is_checkpoint(payload) or not payload.get("reference") is Dictionary
			or not payload.get("identity") is Dictionary or not payload.get("flags") is Dictionary
			or not payload.get("stage") is Dictionary or not payload.get("audio") is Dictionary
			or not payload.get("section") is String or payload.reference.get("source") != "Prelude"
			or payload.reference.get("scene") != selected.scene or payload.reference.get("step") != step.get("id")
			or step.get("kind") != "line"):
		return false
	if (payload.schema == CHECKPOINT_MOTION) != Bookmark.extended(payload.stage):
		return false
	var value := body(step)
	var identity: Dictionary = payload.identity
	return not value.is_empty() and identity.get("chapter_row") == selected.row \
		and identity.get("source_sha256") == selected.source_sha256 \
		and identity.get("stage_program_sha256") == selected.stage_program_sha256 \
		and identity.get("display_pc") == value.pc and identity.get("display_sha256") == value.text.display.sha256


func staff_tail(flags: Dictionary, main_frame: Dictionary, continuation: Dictionary) -> Dictionary:
	if flags.get("66", 0) == 0 or flags.get("8") != 0 \
			or continuation.get("status") != "call_original_staff" or continuation.get("call_pc") != 3124 \
			or main_frame.get("scene") != "main.sob" or main_frame.get("kind") != "source_root" \
			or main_frame.get("id", "").is_empty():
		return {}
	return _contract.get("staff", {}).merged({"parent_frame": main_frame.id,
		"epoch": main_frame.epoch, "visit_id": main_frame.visit_id}, true)
