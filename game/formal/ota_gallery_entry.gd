extends RefCounted
## The player menu uses the original Gallery gates and named MAIN call.

const Table := preload("ota_gallery_rows.gd")
const Author := preload("res://formal/ota_author_addendum.gd")
const TITLE_OPTION := "ota-gallery"
const CLOSE_OPTION := "ota-gallery-close"
const ITEM_PREFIX := "ota-gallery:"
const STATE_KEY := "gallery_frame"
const SC05_CHAPTER_PAGE := "sc05_chapter_return_page_v1"
const REPLAY_PARENT := 2112
const GALLERY_PARENT := 1904
const TITLE_PARENT := 1416


static func matches_title(ref: Dictionary, step: Dictionary) -> bool:
	return ref.get("source") == "OTA" and ref.get("scene") == "title" \
		and ref.get("step") == "ota-entry-title" and step.get("id") == "ota-entry-title" \
		and step.get("resolver") == "ota.open_entry"


static func matches_menu(ref: Dictionary, step: Dictionary) -> bool:
	return ref.get("source") == "OTA" and ref.get("scene") == "gallery" \
		and ref.get("step") == "blocked-exit" and step.get("id") == "blocked-exit" \
		and step.get("kind") == "blocked" and step.get("reason") == "body_not_linked" \
		and step.get("origin", {}).get("site") == "gallery"


static func open_title(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String) -> Dictionary:
	if not matches_title(ref, step) or not _current(local, epoch) or not local.get("root", "").is_empty() \
			or not local.get("subcalls", []).is_empty():
		return {}
	var next := local.duplicate(true)
	var flags: Dictionary = next.flags
	flags["282"] = 4
	flags["267"] = 0
	next["mode"] = "gallery"
	next["root_role"] = "gallery"
	next[STATE_KEY] = {"epoch": epoch, "phase": "menu", "parent_site": GALLERY_PARENT,
		"title_event": 6, "title_site": 22112}
	return {"local": next, "main_site": GALLERY_PARENT, "first_call": 1924}


static func choices(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String) -> Array[Dictionary]:
	if not matches_menu(ref, step) or not _in_menu(local, epoch):
		return []
	var options: Array[Dictionary] = []
	for scene: String in Table.ENTRIES:
		var row: Dictionary = Table.ENTRIES[scene]
		var enabled := _unlocked(local, row.flag)
		options.append({"id": ITEM_PREFIX + scene, "text": row.name if enabled else "已锁定", "enabled": enabled})
	options.append({"id": CLOSE_OPTION, "text": "返回后日谈标题", "enabled": true})
	return options


static func choose(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, id: String) -> Dictionary:
	if not matches_menu(ref, step) or not _in_menu(local, epoch):
		return {}
	if id == CLOSE_OPTION:
		var leaving := local.duplicate(true)
		leaving["flags"]["282"] = 0
		leaving["mode"] = "ordinary"
		leaving["root_role"] = "ordinary"
		leaving.erase(STATE_KEY)
		return {"kind": "title", "local": leaving, "main_site": TITLE_PARENT,
			"g284_write": {"element": 0, "value": 1}}
	if not id.begins_with(ITEM_PREFIX):
		return {}
	var scene := id.trim_prefix(ITEM_PREFIX)
	var row := _entry(scene)
	if row.is_empty() or not _unlocked(local, row.flag):
		return {}
	var next := local.duplicate(true)
	var flags: Dictionary = next.flags
	flags["282"] = 1
	flags["267"] = 1
	next["root"] = scene
	# Match the normal work entry's cleared transient branch data.
	next["subcalls"] = []
	next["selected"] = {}
	next["emitted"] = {}
	next["branch"] = {}
	next.erase("native_graph_choice")
	next.erase("pending_service")
	var parent := int(row.get("dispatch_site", REPLAY_PARENT))
	next[STATE_KEY] = {"epoch": epoch, "phase": "playing", "parent_site": parent,
		"scene": scene, "tab": row.tab, "g283_name": scene.to_upper()}
	return {"kind": "replay", "local": next, "main_site": parent,
		"target": {"source": "OTA", "scene": scene, "original_offset": row.start}}


static func bind_entry(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var frame := _frame_for(ref, local, epoch)
	if frame.is_empty() or visit.is_empty():
		return {}
	var row := _entry(frame.scene)
	var cursor: Dictionary = ref.get("native_cursor", {})
	var origin: Dictionary = step.get("origin", {}).get("site", {})
	var expected: String = row.get("entry_step", "ota:%s:%d" % [frame.scene, row.start])
	if frame.has("entry_visit") or ref.get("step") != expected or step.get("id") != expected \
			or cursor.get("source") != "OTA" or cursor.get("scene") != frame.scene \
			or cursor.get("coordinate") != "TOB_FILE" or cursor.get("site") != row.start \
			or origin.get("coordinate") != "TOB_FILE" or origin.get("offset") != row.start \
			or origin.get("record_sha256") != row.entry_record:
		return {}
	var next := local.duplicate(true)
	next[STATE_KEY]["entry_visit"] = visit
	return next


static func active_replay(ref: Dictionary, local: Dictionary, epoch: String, visit: String) -> bool:
	var frame := _frame_for(ref, local, epoch)
	return not frame.is_empty() and not visit.is_empty() and frame.get("entry_visit") == visit


static func returned(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String,
		visit: String, status: int, source_site: int) -> Dictionary:
	if status != 0 or not active_replay(ref, local, epoch, visit) or not local.get("subcalls", []).is_empty():
		return {}
	var row := _entry(ref.scene)
	var terminal: Dictionary = row.ret
	var origin: Dictionary = step.get("origin", {}).get("site", {})
	var record: String = origin.get("record_sha256", "")
	if record.is_empty():
		for site: Dictionary in step.get("args", {}).get("sites", []):
			if site.get("offset") == source_site and site.get("rule") == "physical_nul":
				record = site.get("source_record", {}).get("raw_sha256", "")
	if ref.get("step") != terminal.step or step.get("id") != terminal.step \
			or source_site != terminal.site or origin.get("offset") != source_site or record != terminal.record_sha256:
		return {}
	var next := local.duplicate(true)
	next["root"] = ""
	var parent := int(row.get("return_parent_site", GALLERY_PARENT))
	next[STATE_KEY] = {"epoch": epoch, "phase": "menu", "parent_site": parent,
		"completed_scene": ref.scene, "returned_from": int(row.get("dispatch_site", REPLAY_PARENT))}
	var chapter_page: Variant = local[STATE_KEY].get(SC05_CHAPTER_PAGE)
	if ref.scene == "sc_05" and chapter_page is String:
		next[STATE_KEY][SC05_CHAPTER_PAGE] = chapter_page
	return {"kind": "gallery", "local": next, "main_site": parent}


static func _frame_for(ref: Dictionary, local: Dictionary, epoch: String) -> Dictionary:
	if not _current(local, epoch) or ref.get("source") != "OTA" or local.get("mode") != "gallery" \
			or local.get("root_role") != "gallery":
		return {}
	var frame: Dictionary = local.get(STATE_KEY, {})
	var scene: String = ref.get("scene", "")
	var row := _entry(scene)
	var flags: Dictionary = local.flags
	if row.is_empty() or frame.get("scene") != scene or local.get("root") != scene \
			or frame.get("epoch") != epoch or frame.get("phase") != "playing" \
			or frame.get("parent_site") != row.get("dispatch_site", REPLAY_PARENT) or frame.get("tab") != row.tab \
			or frame.get("g283_name") != scene.to_upper() or flags.get("282") != 1 or flags.get("267") != 1 \
			or not _unlocked(local, row.flag):
		return {}
	return frame


static func _entry(scene: String) -> Dictionary:
	var row: Dictionary = Table.ENTRIES.get(scene, {})
	if scene != "sr" or not Author.active():
		return row
	var staff := Author.staff()
	var gallery: Dictionary = staff.get("gallery", {})
	var ordered: Array = staff.get("original_order", [])
	if gallery.get("root") != scene or gallery.get("G26") != "preserve" or ordered.size() != 5 \
			or gallery.get("dispatch", {}).get("coordinate") != "SOB_CODE" \
			or gallery.get("return", {}).get("coordinate") != "SOB_CODE":
		return {}
	var start: Dictionary = ordered.front()
	var tail: Dictionary = ordered.back()
	return row.merged({"start": start.offset, "entry_step": gallery.entry_step, "entry_record": start.record_sha256,
		"ret": {"site": tail.offset, "step": gallery.return_step, "record_sha256": tail.record_sha256},
		"dispatch_site": gallery.dispatch.offset, "return_parent_site": gallery["return"].offset}, true)


static func _in_menu(local: Dictionary, epoch: String) -> bool:
	if not _current(local, epoch) or local.get("mode") != "gallery" or local.get("root_role") != "gallery" \
			or not local.get("root", "").is_empty() or not local.get("subcalls", []).is_empty():
		return false
	var frame: Dictionary = local.get(STATE_KEY, {})
	return frame.get("epoch") == epoch and frame.get("phase") == "menu" \
		and frame.get("parent_site") == GALLERY_PARENT


static func _current(local: Dictionary, epoch: String) -> bool:
	return not epoch.is_empty() and local.get("epoch") == epoch and local.get("flags") is Dictionary


static func _unlocked(local: Dictionary, word: int) -> bool:
	var value: Variant = local.flags.get(str(word), 0)
	return (value is int or value is float) and (int(value) & 0xffffffff) != 0
