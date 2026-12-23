extends RefCounted

const Data := preload("ota_notice_data.gd")


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	var scene: String = ref.get("scene", "")
	var row: Dictionary = Data.ROWS.get(scene, {})
	if ref.get("source") != "OTA" or row.is_empty():
		return {}
	var id := "ota:%s:%d" % [scene, row.site]
	var origin: Dictionary = step.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	if (ref.get("step") != id or step.get("id") != id or origin.get("system") != "OTA"
			or origin.get("source_sha256") != row.tob or site.get("coordinate") != "TOB_FILE"
			or int(site.get("offset", -1)) != row.site or site.get("record_sha256") != row.record):
		return {}
	return {"source": "OTA", "scene": scene, "coordinate": "TOB_FILE", "site": row.site, "record_sha256": row.record}


static func recognizes(ref: Dictionary, step: Dictionary) -> bool:
	return not cursor(ref, step).is_empty()


static func plan(ref: Dictionary, step: Dictionary, context: Dictionary) -> Dictionary:
	var at := cursor(ref, step)
	if at.is_empty():
		return {"kind": "unhandled"}
	if (str(context.get("root", "")).is_empty() or str(context.get("epoch", "")).is_empty()
			or str(context.get("visit_id", "")).is_empty() or context.get("mode") not in ["ordinary", "gallery"]):
		return _block("ota_notice_needs_active_parent")
	var row: Dictionary = Data.ROWS[at.scene]
	var flags: Dictionary = context.get("flags", {})
	var seen := int(flags.get(str(row.seen), 0)) != 0
	if row.outer_gate != null and seen:
		return _block("ota_notice_entered_past_outer_gate")
	var show_notice: bool = not seen and (row.gate == null or (int(flags.get(str(row.gate), 0)) & 1) != 0)
	var writes := {}
	for word: String in row.always_writes:
		writes[word] = 1
	if show_notice:
		writes[str(row.seen)] = 1
		if row.mark_pair:
			writes["16"] = 1
	if row.stop_voice:
		var immediate := writes if row.write_before_stop else {}
		var after_stop := {} if row.write_before_stop else writes
		var request := _wait(at, step, context, &"voice", immediate)
		request.pending.merge({"show_notice": show_notice, "after_stop": after_stop})
		return request
	if show_notice:
		return _wait(at, step, context, &"modal", writes)
	return _next(at, row, writes)


static func finish(ref: Dictionary, step: Dictionary, context: Dictionary, receipt: Dictionary) -> Dictionary:
	var at := cursor(ref, step)
	if at.is_empty():
		return {"kind": "unhandled"}
	var pending: Dictionary = context.get("pending_service", {})
	var stage: String = pending.get("stage", "")
	var id := _operation(at, context, stage)
	if (stage not in ["voice", "modal"] or pending.get("site") != at.site or pending.get("operation_id") != id
			or receipt.get("operation_id") != id or receipt.get("epoch") != context.get("epoch")
			or receipt.get("visit_id") != context.get("visit_id") or receipt.get("released") != true
			or receipt.get("ok") != true):
		return _block("ota_notice_stale_or_still_waiting")
	var row: Dictionary = Data.ROWS[at.scene]
	if stage == "voice":
		if receipt.get("status") != "stopped" or receipt.get("physical_slot") != 6 \
				or receipt.get("loaded_slot_retained") != true:
			return _block("ota_notice_voice_not_retired")
		return _wait(at, step, context, &"modal", pending.after_stop) if pending.show_notice \
			else _next(at, row, pending.after_stop)
	if receipt.get("source") != "OTA" or receipt.get("scene") != at.scene or receipt.get("site") != at.site:
		return _block("ota_notice_wrong_modal_owner")
	match receipt.get("native_result"):
		1:
			if receipt.get("input_intent") != "button_1":
				return _block("ota_notice_missing_original_button_result")
		0:
			if receipt.get("input_intent") not in ["bucket5", "story_selector1"]:
				return _block("ota_notice_missing_original_cancel_result")
		-2:
			if receipt.get("status") != "original_renderer_unavailable":
				return _block("ota_notice_unsupported_render_failure")
		_:
			return _block("ota_notice_original_parent_not_returned")
	return _next(at, row, {})


static func _wait(at: Dictionary, step: Dictionary, context: Dictionary, stage: StringName, writes: Dictionary) -> Dictionary:
	var operation := _operation(at, context, stage)
	var action := {"id": step.id, "command": "ota.service.notice", "args": {"stage": String(stage),
		"site": at.site, "operation_id": operation}, "wait": "complete", "native_dispatched": true,
		"origin": step.origin.duplicate(true)}
	return {"kind": "wait", "observed": at, "operation_id": operation, "action": action,
		"write_flags": writes, "pending": {"operation_id": operation, "site": at.site, "stage": String(stage)}}


static func _next(at: Dictionary, row: Dictionary, writes: Dictionary) -> Dictionary:
	return {"kind": "next", "observed": at, "next_site": row.to, "next_steps": [row.to_step],
		"write_flags": writes}


static func _operation(at: Dictionary, context: Dictionary, stage: String) -> String:
	return "OTA/%s/%s/%s@%d/H58-%s" % [context.get("epoch", ""), context.get("visit_id", ""),
		at.scene, at.site, stage]


static func _block(reason: String) -> Dictionary:
	return {"kind": "blocked", "reason": reason}
