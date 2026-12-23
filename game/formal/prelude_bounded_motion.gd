extends RefCounted

const TABLE_SHA := "741ee954f5a382adaba6de81a502d9f3d85d63b61dd0882d9efc14e2edf65d71"
const SAMPLE_BASIS := "compatible_ot_preview_not_prelude_native"

var _sites := {}


func bind(path: String) -> bool:
	_sites.clear()
	if FileAccess.get_sha256(path) != TABLE_SHA:
		return false
	var table: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not table is Dictionary or table.get("schema") != "prelude-source-bounded-motion/1" \
			or table.get("sampling") != SAMPLE_BASIS or table.get("callee") != 89004 \
			or table.get("notation") != "$" or table.get("sites", {}).size() != 47:
		return false
	_sites = table.sites
	return true


func original_call(context: Dictionary, row: Dictionary, stage: Dictionary) -> Dictionary:
	var site: Dictionary = _sites.get("%s:%d" % [context.scene, int(context.pc)], {})
	var args: Dictionary = row.get("args", {})
	if (site.is_empty() or row.get("method") != "actor_motion" or row.get("disposition") != "candidate"
			or row.get("callee") != 89004 or args.get("motion") != "$" or args.get("group") != 0
			or args.get("slot") != site.slot or args.get("duration_ms") != site.duration_ms
			or context.raw_sha256 != site.raw_sha256 or row.get("raw_span_sha256") != site.raw_span_sha256
			or context.source_sha256 != site.source_sha256 or stage.get("stage_adapter") != site.stage_adapter
			or stage.get("stage_program", {}).get("sha256") != site.stage_program_sha256):
		return {}
	return site


func actual_slot(context: Dictionary, row: Dictionary, stage_pin: Dictionary, stage) -> Dictionary:
	var site := original_call(context, row, stage_pin)
	if site.is_empty() or stage.pages.size() != 2 or not stage.transition.is_empty() or not stage.quake.is_empty():
		return {}
	var group: int = stage.front
	var slot: int = int(site.slot)
	var job: String = stage._motion_key(group, slot)
	# The present implementation does not replace a still-owned job at this
	# slot. Original replacement requires the existing H201 owner's result.
	if stage.motions.has(job) or stage.actor_zooms.has(job):
		return {}
	var actor: Dictionary = stage.pages[group].actors.get(slot, {})
	var required: Variant = site.required_live_asset
	if (not actor.get("texture") is Texture2D or not actor.get("source_bookmark_picture") is Dictionary
			or (required != null and actor.get("asset_key") != required)):
		return {}
	return {"sampling": SAMPLE_BASIS, "duration_ms": int(site.duration_ms), "slot": slot,
		"group": 0, "asset_key": actor.asset_key, "original_scope_sha256": TABLE_SHA}
