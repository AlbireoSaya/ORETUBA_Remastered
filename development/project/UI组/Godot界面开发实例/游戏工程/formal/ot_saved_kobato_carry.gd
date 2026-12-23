extends RefCounted

const Pictures := preload("res://formal/ot_picture_calls.gd")
const Parts := preload("res://formal/navigation_parts.gd")
const PREVIOUS := {"source":"OT","scene":"s04_05i.sob","step":"line-482"}
const CHOICE := {"source":"OT","scene":"s04_05i.sob","step":"native-choice-21940"}
const ENTRY := {"source":"OT","scene":"s04_06j2.sob","step":"g08:ot_s04_06j2:bg[0]"}
const TARGET := {"source":"OT","scene":"s04_06j2.sob","step":"line-9"}
const EDGE := "OT:s04_05i.sob@SOB_CODE:21940:choice_1:OT:s04_06j2.sob"
const LEGACY := "res://media/d3/d327a9999097ace063dbbb49eb824081936b884a16add696437d638534cf8b29.jpg"
const BG70 := "res://media/61/614987ff7c08842d009b3e9ac5efccb6b1b31871a362e5b304ec5f5667ec089d.png"
const KEY := "OT:PIC.LPK/bg70.elg"
const ORIGINAL := "rgba8:800x600:1:17a13ff17aec1073e5701877bea55f3bf03fb21018880f9132e565c14ac9fb2e"


static func prepare(catalog, bookmark: Dictionary, history: Dictionary) -> Dictionary:
	var runtime: Dictionary = bookmark.get("runtime",{})
	var stage: Dictionary = bookmark.get("presentation",{}).get("stage",{})
	var legacy: Dictionary = stage.get("background",{}).get("asset",{})
	if catalog == null or catalog.picture_library_status() != "active" or runtime.get("reference") != TARGET \
			or legacy.get("files",{}).get("main") != LEGACY or runtime.has("whole_upgrade_visit_v1"):
		return {"bookmark":bookmark,"history":history}
	if not _old_frame_matches(stage,legacy) or not _actual_predecessor_branch(runtime):
		return _failure("ot_saved_bg70_legacy_branch_unproved")
	var evidence := _history_at(history,runtime)
	if evidence.is_empty():
		return _failure("ot_saved_bg70_original_front_history_unproved")
	var picture: Dictionary = evidence.front.asset
	var ask := {"source":"OT","scene":PREVIOUS.scene,"site":16780,"use_id":50595,"asset_key":KEY,"role":"background"}
	var row: Dictionary = catalog.picture_selection_record(ask)
	if row.get("evidence",{}).get("native_identity") != ORIGINAL:
		return _failure("ot_saved_bg70_current_original_identity_unproved")
	var binding := Pictures.bind_at(catalog,PREVIOUS.scene,16780,picture,["background"],50595)
	if binding.get("ok") != true or catalog.texture(binding.asset) == null:
		return _failure("ot_saved_bg70_approved_image_unavailable")
	var corrected_front: Dictionary = evidence.front.merged({"asset":binding.asset},true)
	# Use the previous visible page from the same slot. The current
	# spare (which includes an actor layer) never becomes the front.
	var fixed_stage := stage.merged({"background":corrected_front},true)
	var fixed_bookmark := _replace_stage(bookmark,fixed_stage)
	var fixed_history := _replace_current_row(history,evidence.target_index,runtime,corrected_front)
	return {"bookmark":fixed_bookmark,"history":fixed_history}


static func _old_frame_matches(stage: Dictionary, asset: Dictionary) -> bool:
	var front: Dictionary = stage.get("background",{})
	var args: Dictionary = front.get("args",{})
	var chapter: Dictionary = stage.get("chapter01",{})
	return asset.get("operation") == "file" and asset.get("files") == {"main":LEGACY} \
		and _numbers(asset.get("geometry",{}).get("raster_size"),[1920,1088]) \
		and args.get("fit") == "contain" and _numbers(args.get("asset_size"),[1920,1088]) \
		and _numbers(args.get("canvas"),[1920,1080]) and not args.has("rect") \
		and stage.get("ot_stage_scope",{}).is_empty() and stage.get("layers",{}).is_empty() \
		and stage.get("pending_background",{}).is_empty() and stage.get("previous_background",{}).is_empty() \
		and chapter.get("prior",{}).is_empty() and chapter.get("transition",{}).is_empty()


static func _actual_predecessor_branch(runtime: Dictionary) -> bool:
	var context: Dictionary = runtime.get("stage_entry_context",{})
	var epoch: Variant = runtime.get("epoch")
	var visit: Variant = runtime.get("visit_id")
	var previous_visit: Variant = context.get("previous_visit_id")
	var ot: Dictionary = runtime.get("state",{}).get("ot",{})
	var flag: Dictionary = ot.get("flags",{})
	var choice: Dictionary = ot.get("last_choice",{})
	return runtime.get("product_id") == "main" and runtime.get("event",{}).get("kind") == "line" \
		and epoch is String and not epoch.is_empty() and visit is String and not visit.is_empty() \
		and previous_visit is String and not previous_visit.is_empty() and previous_visit != visit \
		and context.get("source") == "OT" and context.get("epoch") == epoch and context.get("visit_id") == visit \
		and context.get("edge_id") == EDGE and context.get("previous") == CHOICE and context.get("target") == ENTRY \
		and context.get("flags",{}).get("864") == 0 and context.get("flags",{}).get("905") == 0 \
		and flag.get("864") == 0 and flag.get("905") == 0 and flag.get("892") == 0 \
		and choice.get("epoch") == epoch and choice.get("visit_id") == previous_visit \
		and choice.get("scene") == CHOICE.scene and choice.get("step") == CHOICE.step \
		and choice.get("row") == 1 and choice.get("h1") == 22764 and choice.get("ret") == 22788


static func _history_at(history: Dictionary, runtime: Dictionary) -> Dictionary:
	var previous_visit: String = runtime.stage_entry_context.previous_visit_id
	var actual_prior: Dictionary = {}
	var target_index := -1
	var rows: Array = history.get("rows",[])
	for index: int in rows.size():
		var b: Dictionary = rows[index].get("bookmark",{})
		var br: Dictionary = b.get("runtime",{})
		if br.get("epoch") != runtime.epoch:
			continue
		if br.get("reference") == PREVIOUS and br.get("visit_id") == previous_visit:
			if not actual_prior.is_empty():
				return {}
			actual_prior = _history_stage(b,history)
		if br.get("reference") == TARGET and br.get("visit_id") == runtime.visit_id:
			if target_index >= 0:
				return {}
			target_index = index
	if target_index < 0 or actual_prior.get("ot_stage_scope") != {"source":"OT","scene":PREVIOUS.scene,"visit_id":previous_visit} \
			or not actual_prior.get("layers",{}).is_empty() or not actual_prior.get("previous_background",{}).is_empty() \
			or not actual_prior.get("chapter01",{}).get("transition",{}).is_empty():
		return {}
	var front: Dictionary = actual_prior.get("background",{})
	var asset: Dictionary = front.get("asset",{})
	var args: Dictionary = front.get("args",{})
	var geo: Dictionary = asset.get("geometry",{})
	if asset.get("asset_key") != KEY or asset.get("operation") != "file" or asset.get("files") != {"main":BG70} \
			or not _numbers(geo.get("native_size"),[800,600]) or not _numbers(geo.get("native_origin"),[0,0]) \
			or not _numbers(geo.get("raster_size"),[1920,1440]) or args.size() != 2 \
			or not _numbers(args.get("rect"),[0,0,800,600]) or not _numbers(args.get("canvas"),[800,600]):
		return {}
	return {"front":front,"target_index":target_index}


static func _history_stage(bookmark: Dictionary, plan: Dictionary) -> Dictionary:
	var value: Variant = bookmark.get("presentation",{}).get("stage")
	if value is int:
		if plan.get("compact") == true:
			value = Parts.part(plan.parts,value,{})
		else:
			var values: Array = plan.get("values",[])
			value = values[value] if value >= 0 and value < values.size() else null
	return value if value is Dictionary else {}


static func _replace_current_row(plan: Dictionary, index: int, runtime: Dictionary, front: Dictionary) -> Dictionary:
	var result := plan.duplicate(false)
	var original: Dictionary = plan.rows[index]
	var row_bookmark: Dictionary = original.bookmark
	var archive_stage := _history_stage(row_bookmark,plan)
	var archive_asset: Dictionary = archive_stage.get("background",{}).get("asset",{})
	if not row_bookmark.runtime.has("whole_upgrade_visit_v1") and _old_frame_matches(archive_stage,archive_asset):
		var incoming: Array = plan.rows.duplicate(false)
		var row := original.duplicate(false)
		row.bookmark = _replace_stage(row_bookmark,archive_stage.merged({"background":front},true))
		incoming[index] = row
		result.rows = incoming
	result.verified_row_repair = {"id":original.id,
		"apply":_repair_existing_row.bind(runtime.epoch,runtime.visit_id,front)}
	return result


static func _repair_existing_row(bookmark: Dictionary, epoch: String, visit: String, front: Dictionary) -> Dictionary:
	var runtime: Dictionary = bookmark.get("runtime",{})
	var stage: Dictionary = bookmark.get("presentation",{}).get("stage",{})
	var asset: Dictionary = stage.get("background",{}).get("asset",{})
	if runtime.get("reference") != TARGET or runtime.get("epoch") != epoch or runtime.get("visit_id") != visit \
			or runtime.has("whole_upgrade_visit_v1") or not _actual_predecessor_branch(runtime) \
			or not _old_frame_matches(stage,asset):
		return {}
	return _replace_stage(bookmark,stage.merged({"background":front},true))


static func _replace_stage(bookmark: Dictionary, stage: Dictionary) -> Dictionary:
	var copy := bookmark.duplicate(false)
	copy.presentation = bookmark.presentation.merged({"stage":stage},true)
	return copy


static func _numbers(value: Variant, expected: Array) -> bool:
	if not value is Array or value.size() != expected.size():
		return false
	for index: int in value.size():
		if not (value[index] is int or value[index] is float) or value[index] != expected[index]:
			return false
	return true


static func _failure(reason: String) -> Dictionary:
	return {"failure":Pictures.load_failure(reason,TARGET)}
