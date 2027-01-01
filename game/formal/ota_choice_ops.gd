extends RefCounted

const Author := preload("res://formal/ota_author_addendum.gd")
const Fields := preload("res://formal/receipt_fields.gd")
## Original common menu protocol. The Route13 C6 owner remains responsible for 13_3c0.

const ACTIVE := "native_graph_choice"
const WAIT := "ota.native_graph.choice_wait_pending"
const PROMPT := "ota.native_graph.native_choice_prompt_pending"
const STAGE := "ota.native_graph.native_choice_stage_pending"
const PHASES := ["prompt", "prompt_prep", "prompt_mark", "menu", "choice_mark", "wait"]
const OPCODES := [null, 14, 12, 13, 12, 17]


static func recognizes(ref: Dictionary, step: Dictionary) -> bool:
	return (ref.get("source") == "OTA" and ref.get("scene") != "13_3c0"
		and (step.get("resolver") == WAIT or step.get("command") in [PROMPT, STAGE]))


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	return _contract(ref, step).get("identity", {})


static func apply(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String,
		read_label: Callable) -> Dictionary:
	if not recognizes(ref, step):
		return {}
	var record := _contract(ref, step)
	if not _on_cursor(ref, record, local, epoch, visit):
		return _blocked("ota_choice_original_cursor_mismatch")
	var phase: int = record["phase"]
	var identity: Dictionary = record["identity"]
	var live: Dictionary = local.get(ACTIVE, {})
	var state := local.duplicate(true)
	var entry := {"kind": "continue", "local": state, "site": identity["site"], "next_site": record["next_site"]}
	if phase == 0:
		if live.get("epoch") == epoch and live.get("visit_id") == visit:
			return _blocked("ota_choice_unfinished_menu")
		var prompt: Dictionary = record["event"].get("chinese", {})
		var body: Variant = prompt.get("text_cn")
		if prompt.get("kind") != "choice_prompt" or not body is String or body.is_empty():
			return _blocked("ota_choice_prompt_unbound")
		live = {"epoch": epoch, "visit_id": visit, "scene": ref["scene"], "binding": record["binding"],
			"prompt": body, "evidence": [], "phase": -1, "next_site": identity["site"]}
	elif not _live_matches(ref, live, record, epoch, visit):
		return _blocked("ota_choice_wrong_predecessor")
	elif phase == 5 and live.get("phase") == 5:
		if not _at_wait(live, record) or _wait_target(ref, step, record, live).is_empty():
			return _blocked("ota_choice_wait_unbound")
		return _choice(local, live, identity)
	if live.get("phase") != phase - 1 or live.get("next_site") != identity["site"]:
		return _blocked("ota_choice_wrong_predecessor")
	live = live.duplicate(true)
	match phase:
		2, 4:
			var slot := _read_mark(record)
			if Author.active():
				var authored_slot := Author.menu_slot(ref.scene, record.menu.id, identity.site, identity.record_sha256)
				if authored_slot != slot:
					return _blocked("ota_choice_author_read_slot_unbound")
				slot = authored_slot
			if slot < 0:
				return _blocked("ota_choice_read_slot_unbound")
			entry["read_slot"] = slot
			if phase == 4:
				live["choice_read_slot"] = slot
		3:
			var shown := _display_options(record, read_label)
			if shown.is_empty():
				return _blocked("ota_choice_labels_unbound")
			live["options"] = shown
		5:
			if _wait_target(ref, step, record, live).is_empty():
				return _blocked("ota_choice_wait_unbound")
	live["evidence"].append(identity)
	live["phase"] = phase
	live["next_site"] = record["next_site"]
	state[ACTIVE] = live
	return _choice(state, live, identity) if phase == 5 else entry


static func accept(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String,
		option_id: String) -> Dictionary:
	if not recognizes(ref, step):
		return {}
	var admitted := _pending(ref, step, local, epoch, visit)
	if admitted.is_empty():
		return _blocked("ota_choice_confirmation_not_waiting")
	var live: Dictionary = local[ACTIVE]
	for row: Dictionary in admitted["record"]["menu"]["options"]:
		if row["id"] != option_id:
			continue
		var updated := local.duplicate(true)
		var flags: Dictionary = updated.get_or_add("flags", {})
		var selection: Dictionary = updated.get_or_add("selected", {})
		var value := int(row["write"]["value"])
		flags["285"] = value
		selection[ref["scene"]] = int(row["row"])
		updated.erase(ACTIVE)
		return {"kind": "jump", "local": updated, "target": admitted["target"], "input_value": int(row["input_value"]),
			"g285": value, "site": admitted["record"]["identity"]["site"], "read_slot": live["choice_read_slot"]}
	return _blocked("ota_choice_option_not_admitted")


static func cancel(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	if not recognizes(ref, step):
		return {}
	var admitted := _pending(ref, step, local, epoch, visit)
	if admitted.is_empty():
		return _blocked("ota_choice_cancellation_not_waiting")
	return {"kind": "cancelled", "local": local, "site": admitted["record"]["identity"]["site"]}


static func _contract(ref: Dictionary, step: Dictionary) -> Dictionary:
	if not recognizes(ref, step) or ref.get("step") != step.get("id"):
		return {}
	var scene: String = ref.get("scene", "")
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if not site is Dictionary or origin.get("system") != "OTA" or not _sha(origin.get("source_sha256")):
		return {}
	var pc: Variant = site.get("offset")
	var digest: Variant = site.get("record_sha256")
	if site.get("coordinate") != "TOB_FILE" or not _offset(pc) or not _sha(digest) \
			or step.get("id") != _step_id(scene, int(pc)):
		return {}
	var args: Dictionary = step.get("args", {})
	var event: Dictionary = args.get("original_event", {})
	var menu: Dictionary = args.get("choice", {})
	var event_site: Dictionary = event.get("site", {})
	var original: Dictionary = event.get("original", {})
	var source_sha: String = origin["source_sha256"]
	if event.get("source") != "OTA" or event.get("scene") != scene or event_site.get("coordinate") != "TOB_FILE" \
			or event_site.get("offset") != pc or original.get("source_sha256") != source_sha:
		return {}
	if not _menu_bound(menu, scene, source_sha):
		return {}
	var phase := _phase(step, args, event, menu, pc, site.get("opcode"))
	if phase < 0:
		return {}
	if Author.active():
		var authored := Author.menu(scene)
		if authored.get("menu_id") != menu.get("id") or authored.get("menu_show", {}).get("offset") != menu.get("prepare_offset") \
				or authored.get("wait", {}).get("offset") != menu.get("wait_offset"):
			return {}
		var bound: Dictionary = authored.get("menu_show" if phase == 3 else "wait" if phase == 5 else "", {})
		if not bound.is_empty() and (bound.get("source_sha256") != source_sha or bound.get("record_sha256") != digest):
			return {}
	if phase == 0:
		if original.get("kind") != "literal" or original.get("id") != step["id"] + ":literal" \
				or original.get("raw_sha256") != digest or original.get("offset") != pc:
			return {}
	elif original.get("site") != step["id"] + ":tob_record" or original.get("op") != OPCODES[phase] \
			or original.get("record_sha256") != digest or event.get("condition", {}).get("kind") != "always":
		return {}
	var lexical: Variant = event.get("next", {}).get("lexical")
	if not lexical is Dictionary or not _offset(lexical.get("offset")) or lexical["offset"] <= pc \
			or original.get("end") != lexical["offset"]:
		return {}
	return {"phase": phase, "identity": {"site": int(pc), "record_sha256": digest},
		"next_site": int(lexical["offset"]), "event": event, "menu": menu,
		"binding": JSON.stringify(menu).sha256_text()}


static func _menu_bound(menu: Dictionary, scene: String, source_sha: String) -> bool:
	var origin: Dictionary = menu.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var publish: Variant = menu.get("prepare_offset")
	var mark: Variant = menu.get("mark_offset")
	var wait: Variant = menu.get("wait_offset")
	var options: Variant = menu.get("options")
	var cancel: Dictionary = menu.get("cancel", {})
	return (menu.get("source") == "OTA" and menu.get("scene") == scene and menu.get("source_sha256") == source_sha
		and menu.get("resolver") == "ota.choice_at" and menu.get("kind") == "dispatch"
		and _offset(publish) and _offset(mark) and _offset(wait) and publish < mark and mark < wait
		and menu.get("id") == "ota-menu-%d" % int(publish) and site.get("coordinate") == "TOB_FILE"
		and site.get("offset") == publish and options is Array and options.size() in [2, 3]
		and cancel.get("preserve_g285") == true and cancel.get("do_not_dispatch_choice") == true)


static func _phase(step: Dictionary, args: Dictionary, event: Dictionary, menu: Dictionary,
		pc: Variant, opcode: Variant) -> int:
	if step.get("resolver") == WAIT:
		return 5 if (step.get("kind") == "dispatch" and args.get("phase") == "wait"
			and opcode == 17 and pc == menu["wait_offset"] and args.get("original_choice_wait_pc") == pc) else -1
	if step.get("kind") != "action":
		return -1
	var anchor: Dictionary = event.get("choice_anchor", {})
	var phase := PHASES.find(anchor.get("role"))
	if phase < 0 or phase == 5 or anchor.get("id") != menu["id"] \
			or anchor.get("original_wait") != menu["wait_offset"] or opcode != OPCODES[phase]:
		return -1
	if phase < 3:
		return phase if step.get("command") == PROMPT and pc < menu["prepare_offset"] else -1
	var expected_phase := "prepare" if phase == 3 else "mark"
	var expected_site: Variant = menu["prepare_offset"] if phase == 3 else menu["mark_offset"]
	return phase if (step.get("command") == STAGE and args.get("phase") == expected_phase
		and pc == expected_site and args.get("original_choice_wait_pc") == menu["wait_offset"]) else -1


static func _on_cursor(ref: Dictionary, record: Dictionary, local: Dictionary, epoch: String, visit: String) -> bool:
	if record.is_empty() or epoch.is_empty() or visit.is_empty() or local.get("epoch") != epoch:
		return false
	var identity: Dictionary = record["identity"]
	var active: Dictionary = ref.get("native_cursor", {})
	return active.get("source") == "OTA" and active.get("scene") == ref.get("scene") \
		and active.get("coordinate") == "TOB_FILE" and active.get("site") == identity["site"] \
		and active.get("record_sha256") == identity["record_sha256"]


static func _live_matches(ref: Dictionary, live: Dictionary, record: Dictionary, epoch: String, visit: String) -> bool:
	return Fields.matches(live.get("epoch"), epoch) and Fields.matches(live.get("visit_id"), visit) \
		and Fields.matches(live.get("scene"), ref.get("scene")) and Fields.matches(live.get("binding"), record.binding) \
		and live.get("evidence") is Array


static func _at_wait(live: Dictionary, record: Dictionary) -> bool:
	return Fields.matches(live.get("phase"), 5) and Fields.matches(live.get("next_site"), record.next_site) \
		and live.evidence.size() == 6 and Fields.matches(live.evidence[5], record.identity)


static func _read_mark(record: Dictionary) -> int:
	var slot: Dictionary = record["event"].get("performance", {}).get("message", {})
	var menu: Dictionary = record["menu"]
	var prompt: bool = record["phase"] == 2
	var target: Variant = menu["prepare_offset"] if prompt else menu["wait_offset"]
	var role := "choice_publish" if prompt else "choice_wait"
	var number: Variant = slot.get("value")
	if not _offset(number) or slot.get("restore_target") != target or slot.get("menu_id") != menu["id"] \
			or slot.get("restore_target_role") != role or record["next_site"] != target:
		return -1
	return int(number)


static func _display_options(record: Dictionary, read_label: Callable) -> Array[Dictionary]:
	var displayed: Array[Dictionary] = []
	if not read_label.is_valid():
		return displayed
	var rows: Array = record["menu"]["options"]
	for i in rows.size():
		var row: Dictionary = rows[i]
		if not _option_bound(row, i) or not row.get("label_ref") is Dictionary:
			return []
		var label: Variant = read_label.call(row["label_ref"])
		if not label is String or label.is_empty():
			return []
		displayed.append({"id": row["id"], "text": label, "enabled": true})
	return displayed


static func _option_bound(row: Dictionary, ordinal: int) -> bool:
	var write: Dictionary = row.get("write", {})
	var target: Dictionary = row.get("target", {})
	return (row.get("id") == "row-%d" % ordinal and row.get("row") == ordinal
		and row.get("input_value") == 20 + ordinal and write.get("bank") == "G0"
		and write.get("index") == 285 and write.get("element") == 0 and write.get("value") == ordinal
		and target.get("source") == "OTA" and target.get("scene") is String and _offset(target.get("original_offset")))


static func _wait_target(ref: Dictionary, step: Dictionary, record: Dictionary, live: Dictionary) -> Dictionary:
	var menu: Dictionary = record["menu"]
	var evidence: Array = live["evidence"]
	var sealed: Dictionary = record["event"].get("performance", {}).get("choice", {})
	var decoded_rows: Array = sealed.get("options", [])
	var requested_rows: Array = menu["options"]
	var visible_rows: Array = live.get("options", [])
	if evidence.size() < 5 or sealed.get("id") != menu["id"] or sealed.get("declined_keeps_g285") != true \
			or decoded_rows.size() != requested_rows.size() or visible_rows.size() != requested_rows.size() \
			or not _offset(live.get("choice_read_slot")):
		return {}
	for i in range(5):
		var position: Dictionary = sealed.get(PHASES[i], {})
		var hash: Variant = position.get("raw_sha256" if i == 0 else "record_sha256")
		if not evidence[i] is Dictionary or not Fields.matches(position.get("offset"), evidence[i].get("site")) \
				or not Fields.matches(hash, evidence[i].get("record_sha256")):
			return {}
	var next_site: int = record["next_site"]
	for i in requested_rows.size():
		var row: Dictionary = requested_rows[i]
		var raw: Dictionary = decoded_rows[i]
		var shown: Dictionary = visible_rows[i]
		if not _option_bound(row, i) or row.get("after_wait") != next_site \
				or raw.get("row") != row["row"] or raw.get("input_value") != row["input_value"] \
				or raw.get("write") != row["write"] or raw.get("target") != row["target"] \
				or not Fields.matches(shown.get("id"), row["id"]) or not is_same(shown.get("enabled"), true):
			return {}
	var target := {"source": "OTA", "scene": ref["scene"], "step": _step_id(ref["scene"], next_site)}
	var candidates: Array = step.get("candidates", [])
	return target if candidates.size() == 1 and candidates[0] == target else {}


static func _pending(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var record := _contract(ref, step)
	if not _on_cursor(ref, record, local, epoch, visit) or record["phase"] != 5:
		return {}
	var live: Dictionary = local.get(ACTIVE, {})
	if not _live_matches(ref, live, record, epoch, visit) or not _at_wait(live, record):
		return {}
	var target := _wait_target(ref, step, record, live)
	return {"record": record, "target": target} if not target.is_empty() else {}


static func _choice(local: Dictionary, live: Dictionary, identity: Dictionary) -> Dictionary:
	return {"kind": "choice", "options": live["options"], "prompt": live["prompt"],
		"ota_choice_cancel": true, "local": local, "site": identity["site"]}


static func _step_id(scene: String, pc: int) -> String:
	return "ota:%s:%d" % [scene, pc]


static func _offset(value: Variant) -> bool:
	return (value is int or (value is float and floorf(value) == value)) and value >= 0


static func _sha(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number(false) and value == value.to_lower()


static func _blocked(error: String) -> Dictionary:
	return {"kind": "blocked", "error": error}
