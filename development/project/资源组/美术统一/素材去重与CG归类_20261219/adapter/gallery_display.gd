extends RefCounted
## Display-only tags for the pinned catalogue. Never return tags as gallery rows.
const CATALOG := "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059"
const SCHEMA := "wingless-gallery-display/1"
const ORDER := ["asuka", "kyo", "misaki", "hiyoko", "naru", "ai", "kobato"]
const MAX_BYTES := 262144

var _tags := {}


func active() -> bool:
	return not _tags.is_empty()


func reset() -> void:
	_tags.clear()


func configure(path: String, verified_sha: String, original_rows: Array) -> bool:
	reset()
	if verified_sha != CATALOG or not FileAccess.file_exists(path):
		return false
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_length() > MAX_BYTES:
		return false
	var size := file.get_length()
	var bytes := file.get_buffer(size)
	return size == bytes.size() and install(bytes, verified_sha, original_rows)


func install(bytes: PackedByteArray, verified_sha: String, original_rows: Array) -> bool:
	reset()
	if verified_sha != CATALOG or bytes.is_empty() or bytes.size() > MAX_BYTES:
		return false
	# The producer writes compact JSON plus LF. A round trip rejects duplicate
	# keys, trailing commas and extra tokens that the engine parser can accept.
	# All valid identifiers, categories and route names in this schema are ASCII.
	for byte: int in bytes:
		if byte > 127 or byte == 0:
			return false
	var parser := JSON.new()
	if parser.parse(bytes.get_string_from_utf8()) != OK:
		return false
	var value: Variant = parser.data
	if (not value is Dictionary or value.size() != 3 or not value.get("schema") is String
			or not value.get("catalog_sha256") is String or not value.get("pictures") is Dictionary
			or value.schema != SCHEMA or value.catalog_sha256 != CATALOG
			or (JSON.stringify(value, "", false) + "\n").to_utf8_buffer() != bytes):
		return false
	var known := {}
	for row: Dictionary in original_rows:
		if row.kind in ["cg", "background", "cutin"]:
			known[row.id] = row
	for id: String in value.pictures:
		var tag: Variant = value.pictures[id]
		if not known.has(id) or not _valid(tag):
			return false
		if tag.kind == known[id].kind and tag.routes == known[id].routes:
			return false
	_tags = value.pictures
	return true


static func _valid(tag: Variant) -> bool:
	if (not tag is Dictionary or tag.size() != 2 or not tag.get("routes") is Array
			or not tag.get("kind") is String or tag.kind not in ["cg", "background", "cutin"]):
		return false
	if tag.kind != "cg":
		return tag.routes.is_empty()
	if tag.routes == ["other"]:
		return true
	var last := -1
	for route: Variant in tag.routes:
		if not route is String:
			return false
		var pos := ORDER.find(route)
		if pos <= last:
			return false
		last = pos
	return last >= 0


# The host has completed _visible_rows, _index_groups and _allowed.
# A locked group supplies its original filter match only. Never inspect a
# hidden variant to decide a caption, a cover, or the count of open variants.
func project(groups: Array, key: String, fits: Callable, family: Callable, highlights: Dictionary) -> Array:
	var result := []
	for item: Dictionary in groups:
		var sealed_match: bool = item.sealed_match
		item.erase("sealed_match")
		if item.variants.is_empty():
			if not sealed_match:
				continue
		else:
			var kept := []
			var names := []
			for row: Dictionary in item.variants:
				var tag: Dictionary = _tags.get(row.id, row)
				if not fits.call(tag, key):
					continue
				kept.append(row)
				if _tags.has(row.id):
					var text: String = "多人" if tag.routes.size() > 1 else family.call(tag)
					names.append("%s·%d" % [text, item.index])
				else:
					names.append(item.title)
			if kept.is_empty():
				continue
			item.variants = kept
			item.display_titles = names
			item.title = names[slot(item, highlights)]
		item.index = result.size() + 1
		result.append(item)
	return result


# In a projected group the same numeric position can represent different
# pictures after a filter changes. Keep picture IDs in the in-memory cursor.
func slot(item: Dictionary, highlights: Dictionary) -> int:
	var marker: Variant = highlights.get(item.id, 0)
	if marker is String:
		for i in item.variants.size():
			if item.variants[i].id == marker:
				return i
		return 0
	return 0 if item.has("display_titles") else int(marker)


func remember(item: Dictionary, variant: int, highlights: Dictionary) -> void:
	if item.has("display_titles"):
		item.title = item.display_titles[variant]
		highlights[item.id] = item.variants[variant].id
	else:
		highlights[item.id] = variant
