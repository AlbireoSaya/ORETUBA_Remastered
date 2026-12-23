extends RefCounted
const FastArt := preload("res://fast/art.gd")
## Original gallery inventory for the fixed six-source release.

const OTReplay := preload("res://formal/ot_gallery_replay_table.gd")
const CODA := "s03_24.sob"
const FILE := "gallery-catalog/index.json"
const SHA := "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059"
const SCHEMA := "wingless-original-gallery/1"
const KINDS := ["cg", "background", "cutin", "recall"]
const SOURCES := ["OT", "OTA", "OTR", "OTV", "NP", "Prelude"]

var _root := ""
var _by_id := {}
var _rows: Array[Dictionary] = []


func configure(root: String) -> bool:
	if root == _root and not _rows.is_empty():
		return true
	var path := root.path_join(FILE)
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.is_empty() or _sha(bytes) != SHA:
		return false
	var value: Variant = JSON.parse_string(bytes.get_string_from_utf8())
	if (not value is Dictionary or value.get("schema") != SCHEMA or not value.get("pictures") is Array
			or not value.get("recalls") is Array):
		return false
	# This shared interlude has an original replay slot but no event CG.
	# Keep all existing card positions and favourite keys stable.
	var coda := _shared_interlude(value.pictures)
	if coda.is_empty():
		return false
	value.recalls.append(coda)
	var entries := {}
	var rows: Array[Dictionary] = []
	for row: Variant in value.pictures + value.recalls:
		if (not row is Dictionary or not row.get("id") is String or row.id.is_empty() or entries.has(row.id)
				or row.get("kind") not in KINDS or not row.get("label") is String
				or not _valid_image(row.get("image")) or not row.get("routes") is Array
				or not row.get("gates") is Array or not row.get("visits") is Array):
			return false
		if row.kind == "recall" and (row.get("source") not in SOURCES or not row.get("scene") is String):
			return false
		entries[row.id] = row
		rows.append(row)
	_root = root
	_rows = rows
	_by_id = entries
	return true


static func _shared_interlude(pictures: Array) -> Dictionary:
	for slot: Dictionary in OTReplay.TABLE:
		if slot.scene != CODA or not slot.admitted:
			continue
		for picture: Dictionary in pictures:
			if picture.kind == "background" and picture.label == "BG70" and "OT:" + CODA in picture.visits:
				return {
					"id": "recall:OT:" + CODA, "kind": "recall", "source": "OT", "scene": CODA,
					"label": "奈落往事", "routes": ["common"], "image": picture.image,
					"gates": [["ot_flags", slot.G_flag]], "visits": [],
					"title_gate": [slot.page, slot.index, slot.H699_action],
					"start": slot.entry.entry_pc, "first_line": slot.entry.first_line,
					"return_site": slot.return.ret_pc,
				}
	return {}


func rows() -> Array[Dictionary]:
	return _rows.duplicate(false)


func recall(id: String) -> Dictionary:
	var found: Dictionary = _by_id.get(id, {})
	return found if found.get("kind") == "recall" else {}


func available(row: Dictionary, profile: Dictionary, mode: String, visited: Callable) -> bool:
	return entitled(row, profile, mode, visited) and present(row)


func present(row: Dictionary) -> bool:
	return not _root.is_empty() and FastArt.exists(_root.path_join(row.image.file))


# Group membership follows permissions. A temporarily absent file must not
# revoke an unlock, shift variant indices or invalidate a saved favourite.
func entitled(row: Dictionary, profile: Dictionary, mode: String, visited: Callable) -> bool:
	if _root.is_empty():
		return false
	if row.kind == "recall" and row.source == "OTA" and not _flag(profile, "side_ota", 249):
		return false
	if mode == "cleared":
		return true
	if row.kind == "recall" and row.source == "NP":
		var closed: Variant = profile.get("np_r10_completed_chapters", [])
		var scene: String = row.scene
		return closed is Array and scene.get_slice(":", scene.count(":")) in closed
	if not row.gates.is_empty():
		for gate: Array in row.gates:
			if gate.size() == 2 and _flag(profile, gate[0], int(gate[1])):
				return true
		return false
	if visited.is_valid():
		for chapter: String in row.visits:
			if visited.call(chapter) == true:
				return true
	return false


func texture_for(row: Dictionary) -> Texture2D:
	if not present(row):
		return null
	var image: Dictionary = row.image
	var path := _root.path_join(image.file)
	var packed := FastArt.info(path)
	if not packed.is_empty():
		if image.sha256 != path.get_file().get_basename() or not FastArt.verified(path, packed, true):
			return null
		var source := FastArt.decode(path)
		if source == null or source.get_size() != Vector2i(int(image.size[0]), int(image.size[1])):
			return null
		return ImageTexture.create_from_image(source)
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.is_empty() or _sha(bytes) != image.sha256:
		return null
	var decoded := Image.new()
	if decoded.load_png_from_buffer(bytes) != OK or decoded.get_size() != Vector2i(int(image.size[0]), int(image.size[1])):
		return null
	return ImageTexture.create_from_image(decoded)


static func _valid_image(image: Variant) -> bool:
	if not image is Dictionary or not image.get("file") is String or not image.get("sha256") is String:
		return false
	var sha: String = image.sha256
	var file: String = image.file
	if sha.length() != 64 or not sha.is_valid_hex_number() or not image.get("size") is Array or image.size.size() != 2:
		return false
	var object := "objects/" + sha.left(2) + "/" + sha + ".png"
	return file in ["gallery-catalog/" + object, "image-library/" + object] and int(image.size[0]) > 0 and int(image.size[1]) > 0


static func _flag(profile: Dictionary, bank: String, flag: int) -> bool:
	var fields: Variant = profile.get(bank)
	if not fields is Dictionary:
		return false
	var value: Variant = fields.get(str(flag))
	return ((value is int or value is float) and is_finite(float(value)) and value == int(value) and value > 0
		and (bank != "ot_flags" or value <= 0xffffffff))


static func _sha(bytes: PackedByteArray) -> String:
	var hashing := HashingContext.new()
	hashing.start(HashingContext.HASH_SHA256)
	hashing.update(bytes)
	return hashing.finish().hex_encode()
