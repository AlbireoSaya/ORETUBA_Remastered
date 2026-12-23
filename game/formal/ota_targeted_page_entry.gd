extends RefCounted
## A reachable native literal alias points at an existing localised page wait.

const Compiled := preload("res://formal/ota_compiled_program.gd")
const Author := preload("res://formal/ota_author_addendum.gd")
const Gallery := preload("res://formal/ota_gallery_entry.gd")
const RULES := {
	"13_2b": {"site": 1772, "mark": 1798, "wait": 1816, "next": 1828, "line": "line-2", "after": "line-3",
		"command": "ota.route13.targeted_page_literal_pending",
		"tob": "09efd100def26c3858044f6b3bff14f457c77931c5fe80835f7fd9eecff4639e",
		"literal": "7a880d9e98e7f85b32de94e5e560cc23b22b4bb12a341b50226deb8c523bd50d"},
	"sc_05": {"site": 893, "mark": 979, "wait": 997, "next": 1009, "line": "line-1", "after": "line-2",
		"command": "ota.native_graph.targeted_page_literal_pending",
		"tob": "1feb9f9b1eb5d58b763ea76b27ed8c513c239b4daad1cbdcfaf20c983f43c5fe",
		"literal": "1b0477d151de46c100770e55b32990283a0e9f715f84e7975b8faccf6e67c0ad"},
}
const MARK_SHA := "9a0e873fd67ef86335f4de091a84ea0063c21390d15cadb8529e61952631d9a8"
const WAIT_SHA := "f46e2ce56b6469eac33885cb54f0283ba3e7350554ffd6fd42c86e66d54da27b"


static func recognizes(ref: Dictionary, step: Dictionary) -> bool:
	if ref.get("source") != "OTA":
		return false
	var rule := _from_source(ref.get("scene", ""))
	return not rule.is_empty() and ref.get("step") == rule.alias and step.get("command") == rule.command


static func matches(store, doc: Dictionary, ref: Dictionary, step: Dictionary, local: Dictionary,
		epoch: String, visit: String) -> bool:
	if not recognizes(ref, step) or not Compiled.admits(ref, step) or step.get("kind") != "action":
		return false
	if ref["scene"] == "sc_05" and not _sc05_entry(ref, local, epoch, visit):
		return false
	var rule := _from_source(ref["scene"])
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	var args: Dictionary = step.get("args", {})
	if (not site is Dictionary or site.get("coordinate") != "TOB_FILE" or site.get("opcode") != null
			or origin.get("source_sha256") != rule.tob or site.get("record_sha256") != rule.literal or site.get("offset") != rule.site
			or args.get("rule") != "tob.literal" or args.get("next", {}).get("lexical", {}).get("offset") != rule.mark
			or args.get("parameters") != null or not args.get("resources", []).is_empty()):
		return false
	if not _at(store.next_reference(doc, step["id"]), ref["scene"], rule.line):
		return false
	if rule.has("incoming") and not _bound_incoming(store, doc, rule.incoming):
		return false
	var line: Dictionary = store.step_at(doc, rule.line)
	var body: Dictionary = line.get("ota_page", {})
	var line_ref: Dictionary = line.get("line_ref", {})
	for field: String in rule.get("line_ref", {}):
		if line_ref.get(field) != rule.line_ref[field]:
			return false
	var successor: Dictionary = store.next_reference(doc, rule.line)
	var following: String = successor.get("step", "")
	return (line.get("kind") == "line" and body.get("step") == rule.line and body.get("message") == 0
		and body.get("literal_pc") == rule.site and body.get("literal_sha256") == rule.literal
		and body.get("mark_pc") == rule.mark and body.get("mark_sha256") == rule.mark_sha
		and body.get("wait_pc") == rule.wait and body.get("wait_sha256") == rule.wait_sha
		and body.get("next_pc") == rule.next and _at(successor, ref["scene"], rule.get("after", following))
		and store.step_at(doc, following).get("ota_page", {}).get("literal_pc") == rule.next)


static func _from_source(scene: String) -> Dictionary:
	if not Author.active():
		var old: Dictionary = RULES.get(scene, {})
		return {} if old.is_empty() else old.merged({"alias": "ota:%s:%d" % [scene, old.site],
			"mark_sha": MARK_SHA, "wait_sha": WAIT_SHA})
	var page := Author.page(scene)
	if page.is_empty():
		return {}
	var source: Dictionary = page.original_target
	return {"alias": page.legacy_target_step, "site": source.offset, "mark": page.mark.offset,
		"wait": page.wait.offset, "next": page.following_pc, "line": page.line_step,
		"command": page.baseline_pending_command, "tob": source.source_sha256, "literal": source.record_sha256,
		"mark_sha": page.mark.record_sha256, "wait_sha": page.wait.record_sha256,
		"line_ref": page.line_ref, "incoming": page.incoming}


static func _bound_incoming(store, doc: Dictionary, incoming: Array) -> bool:
	if incoming.is_empty():
		return false
	for binding: Dictionary in incoming:
		var step: Dictionary = store.step_at(doc, binding.source_step)
		var origin: Dictionary = step.get("origin", {})
		var position: Dictionary = origin.get("site", {})
		var declared: Dictionary = binding.original
		if origin.get("source_sha256") != declared.source_sha256 or position.get("coordinate") != "TOB_FILE" \
				or position.get("offset") != declared.offset or position.get("opcode") != declared.opcode \
				or position.get("record_sha256") != declared.record_sha256:
			return false
	return true


static func _sc05_entry(ref: Dictionary, local: Dictionary, epoch: String, visit: String) -> bool:
	# The original Gallery falls through the display setup to the same literal
	# reached by the ordinary child's branch. Both still use the original wait.
	if _ordinary_child(local, epoch, visit):
		return true
	return local.get("subcalls", []).is_empty() and Gallery.active_replay(ref, local, epoch, visit)


static func _ordinary_child(local: Dictionary, epoch: String, visit: String) -> bool:
	var frames: Array = local.get("subcalls", [])
	if frames.is_empty() or local.get("epoch") != epoch or local.get("root") != "62_1a":
		return false
	var frame: Dictionary = frames.back()
	return frame.get("native_graph") == true and frame.get("epoch") == epoch and frame.get("callee_visit") == visit \
		and frame.get("caller") == "62_1b" and frame.get("callee") == "sc_05" \
		and frame.get("resume", {}).get("original_offset") == 1597


static func _at(target: Dictionary, scene: String, line: String) -> bool:
	return target.get("source") == "OTA" and target.get("scene") == scene and target.get("step") == line
