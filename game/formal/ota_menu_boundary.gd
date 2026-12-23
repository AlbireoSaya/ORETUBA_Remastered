extends RefCounted
const Route13 := preload("res://formal/side_ota_route13_choice.gd")
const Manuscript := preload("res://formal/manuscript.gd")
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


static func valid_bookmark(ref: Dictionary, step: Dictionary, bookmark: Dictionary) -> bool:
	var route13: bool = ref.get("source") == "OTA" and ref.get("scene") == Route13.SCENE and step.get("resolver") == "ota.route13.choice_wait_pending"
	if not owns(ref, step) and not route13:
		return true
	if (not route13 and step.get("resolver") != Menus.WAIT) or bookmark.get("resume", {}).get("step") != step:
		return false
	var entry := ref.duplicate(true)
	entry["native_cursor"] = bookmark.get("native_cursor", {})
	var local: Dictionary = bookmark.get("state", {}).get("side", {}).get("OTA", {})
	var event: Dictionary = bookmark.get("event", {})
	var live: Dictionary
	if route13:
		var pending: Dictionary = local.get("route13_choice", {})
		if Route13.source_position(ref,step) != 9546 or not Route13.cursor_matches(entry,9546,Route13.RECORDS[9546]) \
				or local.get("epoch") != bookmark.get("epoch") or pending.get("visit_id") != bookmark.get("visit_id") \
				or pending.get("position") != 9546 or not pending.get("options") is Array or pending.options.size() != 2 \
				or not pending.get("prompt") is String:
			return false
		live = {"kind": "choice", "prompt": pending.prompt, "options": pending.options, "ota_choice_cancel": true}
	else:
		live = Menus.apply(entry, step, local, bookmark.get("epoch", ""), bookmark.get("visit_id", ""), Callable())
	# Older Player events omitted the cancellation capability from a verified wait.
	# Its original value comes from the matched wait and its same-visit state.
	var saved_cancel: Variant = event.get("ota_choice_cancel", live.get("ota_choice_cancel"))
	if live.get("kind") != "choice" or event.get("kind") != "choice" or saved_cancel != true:
		return false
	if event.get("options") == live.get("options") and event.get("prompt") == live.get("prompt") and not event.has("prompt_speaker"):
		return true
	# Compare whole option arrays including IDs, visibility and prompt.
	# A pre-update save can use exactly the old translation of this menu.
	for previous:bool in [false,true]:
		var localized := {"options": live.options.duplicate(true), "prompt": live.prompt}
		if Manuscript.localize_menu(localized, ref, previous) and event.get("options")==localized.options and event.get("prompt")==localized.prompt and event.get("prompt_speaker")==localized.get("prompt_speaker"):
			return true
	return false


static func _blocked(error: String) -> Dictionary:
	return {"kind": "blocked", "error": error}
