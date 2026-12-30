extends RefCounted
## Read-only display projection. Reached nodes and jump tickets remain historical.

const OTAEntries := preload("res://formal/flow_ota_additional_entry.gd")
const ScriptTextFormat := preload("res://formal/script_text_format.gd")
const SCHEMA := "wingless-nine-page-chapter-directory/1"
const PAGE_IDS := ["common", "asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki", "prelude"]

var chapters: Dictionary = {}
var views: Array = []
var layout_edges: Array = []
var pending_nodes: Dictionary = {}
var ordinary_children: Dictionary = {}
var prelude_services: Dictionary = {}
var entries_by_node: Dictionary = {}
var entries_by_id: Dictionary = {}
var picture_sources: Dictionary = {}


func load_file(path: String) -> bool:
	var data: Variant = preload("res://fast/ledger.gd").document(path)
	if not data is Dictionary or data.get("schema") != SCHEMA:
		return false
	var rows: Variant = data.get("chapters")
	var pages: Variant = data.get("views")
	var children: Variant = data.get("ordinary_ota_children")
	var services: Variant = data.get("prelude_native_frames")
	if not rows is Dictionary or not pages is Array or pages.size() != PAGE_IDS.size() \
			or not children is Dictionary or not services is Dictionary or not data.get("layout_edges") is Array:
		return false
	var placements := {}
	var pending := {}
	for index in pages.size():
		var page: Variant = pages[index]
		if not page is Dictionary or page.get("id") != PAGE_IDS[index] \
				or not _nonempty_string(page.get("label")) or not page.get("nodes") is Array:
			return false
		for placement: Variant in page["nodes"]:
			if not placement is Dictionary or not _nonempty_string(placement.get("node_id")):
				return false
			var id: String = placement["node_id"]
			var chapter: Variant = rows.get(id)
			if placements.has(id) or not chapter is Dictionary or chapter.get("page") != page["id"] \
					or not _nonempty_string(chapter.get("title")) or id == chapter["title"]:
				return false
			placements[id] = true
			if page["id"] == "prelude":
				if not id.begins_with("Prelude:") or chapter.get("identity_scope") != "prelude_source":
					return false
				pending[id] = true
	for id: Variant in rows:
		if not id is String or not rows[id] is Dictionary:
			return false
		var states := int(placements.has(id)) + int(children.has(id)) + int(services.has(id))
		if states != 1:
			return false
	for id: Variant in children:
		var rule: Variant = children[id]
		if not rows.has(id) or not id.begins_with("OTA:") or not rule is Dictionary \
				or not placements.has(rule.get("story_parent")) or not rule.get("call") is Dictionary:
			return false
	for id: Variant in services:
		if not rows.has(id) or not id.begins_with("Prelude:") or placements.has(id):
			return false
	for edge: Variant in data["layout_edges"]:
		if not edge is Dictionary or not placements.has(edge.get("from")) or not placements.has(edge.get("to")):
			return false
	for id: String in rows:
		if placements.has(id):
			var copy := ScriptTextFormat.chapter(id)
			if _nonempty_string(copy.get("title")):
				rows[id]["title"] = copy.title
			else:
				rows[id]["title"] = ScriptTextFormat.revised_ot_title(rows[id]["title"])
	chapters = rows
	views = pages
	layout_edges = data["layout_edges"]
	pending_nodes = pending
	ordinary_children = children

	var products := {}
	var ids := {}
	var sources: Variant = data.get("prelude_picture_sources")
	var prelude: Variant = data.get("prelude_entries")
	var additions: Variant = data.get("ending_entry_locations")
	if not prelude is Array or prelude.size() != 6 or not additions is Dictionary \
			or not sources is Dictionary or sources.size() != pending.size():
		return false
	for key: String in pending:
		if not sources.get(key) is String or sources[key].length() != 64:
			return false
	for slot in prelude.size():
		var item: Dictionary = prelude[slot]
		var parent: Dictionary = item["native_main"]
		var node: String = item["entry"]
		var id: String = item["id"]
		if not pending.has(node) or parent["row"] != slot or not node.begins_with("Prelude:") \
				or not _nonempty_string(id) or ids.has(id) or products.has(node):
			return false
		var product := {"kind": "prelude", "id": id, "page": "prelude", "node": node,
			"row": slot, "scene": node.trim_prefix("Prelude:")}
		products[node] = product
		ids[id] = product
	for node: String in additions:
		var item: Dictionary = additions[node]
		var id: String = item["entry"]["id"]
		if not placements.has(node) or not _nonempty_string(id) or ids.has(id) or products.has(node):
			return false
		var product := {"kind": item["kind"], "id": id, "page": item["parent_page"], "node": node}
		products[node] = product
		ids[id] = product
	for id: String in OTAEntries.entries():
		var route := OTAEntries.route(id)
		var node: String = "OTA:" + route["scene"]
		if not placements.has(node) or ids.has(id) or products.has(node):
			return false
		var product := {"kind": "ota_original", "id": id, "page": rows[node]["page"], "node": node}
		products[node] = product
		ids[id] = product
	prelude_services = services
	entries_by_node = products
	entries_by_id = ids
	picture_sources = sources
	return true


func location(node_id: String, runtime: Dictionary = {}) -> Dictionary:
	var chapter: Dictionary = chapters.get(node_id, {})
	if _nonempty_string(chapter.get("title")):
		return {"page": chapter["page"], "node_id": node_id}
	if ordinary_children.has(node_id):
		var rule: Dictionary = ordinary_children[node_id]
		if _owns_ordinary_child(rule, runtime):
			return {"page": rule["parent_page"], "node_id": rule["story_parent"]}
		return {}
	if prelude_services.has(node_id):
		return {"page": "prelude", "node_id": ""}
	return {}


func title(node_id: String, runtime: Dictionary = {}) -> String:
	var found := location(node_id, runtime)
	return str(chapters.get(found.get("node_id", ""), {}).get("title", ""))


static func _owns_ordinary_child(rule: Dictionary, runtime: Dictionary) -> bool:
	var reference: Variant = runtime.get("reference")
	if not reference is Dictionary or reference.get("source") != "OTA" or reference.get("scene") != rule["callee_scene"]:
		return false
	var epoch: Variant = runtime.get("epoch")
	var visit: Variant = runtime.get("visit_id")
	if not _nonempty_string(epoch) or not _nonempty_string(visit):
		return false
	var state: Variant = runtime.get("state")
	var side: Variant = state.get("side") if state is Dictionary else null
	var local: Variant = side.get("OTA") if side is Dictionary else null
	if not local is Dictionary or local.get("mode") != "ordinary" or local.get("epoch") != epoch or local.has("gallery_frame"):
		return false
	var frames: Variant = local.get("subcalls")
	if not frames is Array or frames.is_empty() or not frames.back() is Dictionary:
		return false
	var frame: Dictionary = frames.back()
	var resume: Variant = frame.get("resume")
	# The compiled op7 admits its call record and records this parent
	# successor signature. Check the active top frame of this same visit.
	return (frame.get("native_graph") == true and frame.get("epoch") == epoch
		and frame.get("callee") == rule["callee_scene"] and frame.get("callee_visit") == visit
		and _nonempty_string(frame.get("caller_visit")) and frame.get("caller_visit") != visit
		and frame.get("caller") == rule["caller_scene"] and resume is Dictionary and resume.get("source") == "OTA"
		and resume.get("scene") == rule["caller_scene"]
		and resume.get("original_offset") == rule["call"]["parent_resume_pc"]
		and frame.get("resume_record_sha256") == rule["parent_resume_record_sha256"])


static func _nonempty_string(value: Variant) -> bool:
	return value is String and not value.is_empty()
