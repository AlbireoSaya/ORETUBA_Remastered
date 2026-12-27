extends RefCounted
## Immutable restore positions. No player archive or read state is imported.

const ROOT := "chapter-entry"
const FILE := "chapter-entry-r01.bin"
const SHA := "47ab5505141319e90068d30f3a3b466a5c14db399a4731953163e621e33ae367"
const ENTRY_COUNT := 680
const SCHEMA := "wingless-cleared-entry/1"
const MAX_BANK_BYTES := 8 * 1024 * 1024
const MAX_BOOKMARK_BYTES := 4 * 1024 * 1024
const SCENE_TREE := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"

var _entries: Dictionary = {}


func configure(data_root: String, catalog_sha: String, directory: RefCounted) -> bool:
	var path := data_root.path_join(ROOT).path_join(FILE)
	var stream := FileAccess.open(path, FileAccess.READ)
	if stream == null or stream.get_length() < 5 or stream.get_length() > MAX_BANK_BYTES:
		return false
	var bytes := stream.get_buffer(stream.get_length())
	if preload("res://fast/integrity.gd").digest(bytes) != SHA or bytes.decode_u32(0) != bytes.size() - 4:
		return false
	var data: Variant = bytes.decode_var(4,false)
	if (not data is Dictionary or data.get("schema") != SCHEMA or data.get("catalog_sha256") != catalog_sha
			or not data.get("entries") is Dictionary or data.entries.size() != ENTRY_COUNT):
		return false
	for id: String in data.entries:
		var row: Variant = data.entries[id]
		if (not directory.chapters.has(id) or directory.ordinary_children.has(id) or directory.prelude_services.has(id)
				or not row is Dictionary or row.get("kind") != _kind(id)
				or not row.get("step") is String or row.step.is_empty()
				or row.get("position") not in ["source_head", "runtime_head", "displayed_line"]
				or not row.get("size") is int or row.size < 1 or row.size > MAX_BOOKMARK_BYTES
				or not row.get("data") is PackedByteArray or row.data.is_empty()):
			return false
	_entries = data.entries
	return true


func offer(id: String) -> Dictionary:
	var row: Dictionary = _entries.get(id, {})
	if row.is_empty():
		return {}
	return {"kind": row.kind, "entry_position": row.position}


func resolve(id: String, chapter: Dictionary, source_sha: String) -> Dictionary:
	var row: Dictionary = _entries.get(id, {})
	if row.is_empty():
		return {}
	var raw: PackedByteArray = row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD)
	if raw.size() != row.size:
		return {}
	var bookmark: Variant = bytes_to_var(raw)
	if not bookmark is Dictionary:
		return {}
	if row.kind == "prelude_checkpoint":
		return {"prelude_checkpoint": bookmark} if _prelude_matches(bookmark, id, row.step, source_sha) else {}
	if not _runtime_matches(bookmark, id, row.step, chapter):
		return {}
	if not preload("res://formal/chapter_entry/dup26.gd").prepare(id, row, bookmark):
		return {}
	preload("res://formal/chapter_entry/ot_background.gd").prepare(bookmark)
	return {"bookmark": bookmark, "target": bookmark.runtime.reference.duplicate(false), "product": bookmark.product}


static func _kind(id: String) -> String:
	return "prelude_checkpoint" if id.begins_with("Prelude:") else "bookmark"


static func _reference_matches(reference: Variant, id: String, step: String) -> bool:
	return (reference is Dictionary and reference.get("source") == id.get_slice(":", 0)
		and reference.get("scene") == id.trim_prefix(id.get_slice(":", 0) + ":") and reference.get("step") == step)


static func _prelude_matches(mark: Dictionary, id: String, step: String, source_sha: String) -> bool:
	var pin: Variant = mark.get("identity")
	return (mark.get("schema") in ["prelude-chapter-checkpoint/1", "prelude-chapter-checkpoint/2"]
		and _reference_matches(mark.get("reference"), id, step)
		and not source_sha.is_empty() and pin is Dictionary and pin.get("source_sha256") == source_sha
		and pin.get("chapter_row") is int and pin.chapter_row in range(6))


static func _runtime_matches(mark: Dictionary, id: String, step: String, chapter: Dictionary) -> bool:
	var runtime: Variant = mark.get("runtime")
	if (not runtime is Dictionary or not mark.get("presentation") is Dictionary
			or not runtime.get("state") is Dictionary or runtime.state.has("profile")
			or runtime.get("scene_tree") != SCENE_TREE or mark.get("product") != runtime.get("product_id")
			or not _reference_matches(runtime.get("reference"), id, step)):
		return false
	var source := id.get_slice(":", 0)
	match source:
		"OTV":
			return mark.product == "main" and runtime.get("entry_pending") == true and step == chapter.get("entry_step")
		"OT", "OTR":
			return mark.product == "main"
		"OTA":
			return mark.product == "after-story"
		"NP":
			return mark.product == "np-asuka"
	return false
