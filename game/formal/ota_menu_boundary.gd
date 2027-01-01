extends RefCounted
const Route13 := preload("res://formal/side_ota_route13_choice.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const Fields := preload("res://formal/receipt_fields.gd")
const Author := preload("res://formal/ota_author_addendum.gd")
## Adapter from the sealed OTA menu plans to the installed ExecutionStore.

const Menus := preload("ota_choice_ops.gd")
const Compiled := preload("ota_compiled_program.gd")


static func owns(ref: Dictionary, step: Dictionary) -> bool:
	return Compiled.owns(ref) and Menus.recognizes(ref, step)


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	if not owns(ref, step) or (step.get("kind") == "action" and not Compiled.admits(ref, step)):
		return {}
	return Menus.cursor(ref, step)


static func phase(store, ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String,
		read_label: Callable) -> Dictionary:
	if not owns(ref, step):
		return {}
	if cursor(ref, step).is_empty():
		return _blocked("常规选择缺少已安装的原位记录")
	var plan := Menus.apply(ref, step, local, epoch, visit, read_label)
	if plan.get("kind") != "continue":
		return plan
	var doc: Dictionary = store.load_scene("OTA", ref["scene"])
	var successor: Dictionary = store.next_reference(doc, step["id"])
	var expected := "ota:%s:%d" % [ref["scene"], int(plan["next_site"])]
	if (successor.get("source") != "OTA" or successor.get("scene") != ref["scene"]
			or successor.get("step") != expected):
		return _blocked("常规选择的原续步与已安装场边不符")
	return plan


static func confirm(store, ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String,
		id: String) -> Dictionary:
	if not owns(ref, step):
		return {}
	var plan := Menus.accept(ref, step, local, epoch, visit, id)
	if plan.get("kind") != "jump":
		return plan
	var doc: Dictionary = store.load_scene("OTA", ref["scene"])
	var target: Dictionary = store.accept_host_target(doc, step["id"], plan["target"])
	if (target.get("source") != plan["target"]["source"] or target.get("scene") != plan["target"]["scene"]
			or target.get("step") != plan["target"]["step"]):
		return _blocked("常规选择确认没有经原等待的唯一后继")
	return plan


static func cancellable_wait(ref: Dictionary, step: Dictionary) -> bool:
	if ref.get("source") == "OTA" and ref.get("scene") == Route13.SCENE:
		return step.get("resolver") == "ota.route13.choice_wait_pending"
	return step.get("resolver") == Menus.WAIT and owns(ref, step)


# The event and the pending menu can both carry the same damaged rows.
# Check their order and availability against the installed wait.
static func _rows_match(options: Variant, original: Array) -> bool:
	if not options is Array or options.size() != original.size() or options.is_empty():
		return false
	for i in options.size():
		var row: Variant = options[i]
		if not row is Dictionary or not Fields.matches(row.get("id"), original[i].id) \
				or not is_same(row.get("enabled"), true) or not row.get("text") is String or row.text.is_empty():
			return false
	return true


static func _saved_wait(ref: Dictionary, step: Dictionary, local: Dictionary, bookmark: Dictionary) -> bool:
	var route13: bool = ref.scene == Route13.SCENE
	var pending: Variant = local.get("route13_choice" if route13 else Menus.ACTIVE)
	if not pending is Dictionary or not Fields.matches(local.get("epoch"), bookmark.epoch) \
			or not Fields.matches(pending.get("visit_id"), bookmark.visit_id) \
			or not pending.get("prompt") is String or pending.prompt.is_empty():
		return false
	var menu: Dictionary = step.args.choice
	if not _rows_match(pending.get("options"), menu.options) or not _rows_match(bookmark.event.get("options"), menu.options):
		return false
	var slot: Variant = pending.get("read_slot" if route13 else "choice_read_slot")
	if Author.active():
		var mark: Dictionary = step.args.original_event.performance.choice.choice_mark
		var expected := Author.menu_slot(ref.scene, menu.id, int(mark.offset), mark.record_sha256)
		if expected < 0 or not Fields.matches(slot, expected):
			return false
	if route13:
		return Fields.matches(pending.get("position"), 9546) and local.get("flags") is Dictionary \
			and local.get("selected") is Dictionary and (Author.active() or Fields.matches(slot, 64))
	return Fields.matches(pending.get("phase"), 5) and local.get("flags", {}) is Dictionary \
		and local.get("selected", {}) is Dictionary


static func valid_bookmark(ref: Dictionary, step: Dictionary, bookmark: Dictionary) -> bool:
	if not cancellable_wait(ref, step):
		return not owns(ref, step)
	var side: Variant = bookmark.get("state", {}).get("side")
	var resume: Dictionary = bookmark.get("resume", {})
	if not side is Dictionary or not side.get("OTA") is Dictionary or not Fields.matches(resume.get("step"), step) \
			or not Fields.matches(resume.get("owner"), "side") or not Fields.matches(resume.get("origin"), "step"):
		return false
	var site: Dictionary = step.origin.site
	var expected := {"source": "OTA", "scene": ref.scene, "coordinate": "TOB_FILE",
		"site": site.offset, "record_sha256": site.record_sha256}
	if not Manuscript.same_source_value(bookmark.get("native_cursor"), expected):
		return false
	var local: Dictionary = side.OTA
	if not _saved_wait(ref, step, local, bookmark):
		return false
	var entry := ref.duplicate(true)
	entry["native_cursor"] = expected
	var event: Dictionary = bookmark.get("event", {})
	var live: Dictionary
	if ref.scene == Route13.SCENE:
		var pending: Dictionary = local.route13_choice
		if Route13.source_position(ref, step) != 9546:
			return false
		live = {"kind": "choice", "prompt": pending.prompt, "options": pending.options, "ota_choice_cancel": true}
	else:
		live = Menus.apply(entry, step, local, bookmark.epoch, bookmark.visit_id, Callable())
	# Older Player events omitted the cancellation capability from a verified wait.
	var saved_cancel: Variant = event.get("ota_choice_cancel", live.get("ota_choice_cancel"))
	if live.get("kind") != "choice" or event.get("kind") != "choice" or not is_same(saved_cancel, true):
		return false
	if event.options == live.options and Fields.matches(event.get("prompt"), live.prompt) and not event.has("prompt_speaker"):
		return true
	# Compare whole option arrays including IDs, visibility and prompt.
	# A pre-update save can use exactly the old translation of this menu.
	for previous:bool in [false,true]:
		var localized := {"options": live.options.duplicate(true), "prompt": live.prompt}
		if Manuscript.localize_menu(localized, ref, previous) and event.options == localized.options \
				and Fields.matches(event.get("prompt"), localized.prompt) \
				and Fields.matches(event.get("prompt_speaker"), localized.get("prompt_speaker")):
			return true
	return false


static func _blocked(error: String) -> Dictionary:
	return {"kind": "blocked", "error": error}
