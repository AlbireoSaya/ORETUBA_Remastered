extends RefCounted
const FastArt := preload("res://fast/art.gd")
const Integrity := preload("res://fast/integrity.gd")
## Original gallery inventory for the fixed six-source release.

const OTReplay := preload("res://formal/ot_gallery_replay_table.gd")
const CODA := "s03_24.sob"
const FILE := "gallery-catalog/index.json"
const FILE_BYTES := 535764
const SHA := "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059"
const SCHEMA := "wingless-original-gallery/1"
const KINDS := ["cg", "background", "cutin", "recall"]
const SOURCES := ["OT", "OTA", "OTR", "OTV", "NP", "Prelude"]

class Inventory:
	extends RefCounted
	var packet: PackedByteArray
	var rows: Array[Dictionary] = []
	var entries := {}
	var flags := {}


# The guide can load on a worker. Share only immutable metadata, and
# release the inventory when the last catalog owner goes away.
static var _shared: WeakRef
static var _lock := Mutex.new()
var _inventory: Inventory
var _root := ""


func configure(root: String) -> bool:
	var file := FileAccess.open(root.path_join(FILE), FileAccess.READ) if not root.is_empty() else null
	var bytes := PackedByteArray()
	if file:
		if file.get_length() == FILE_BYTES:
			bytes = file.get_buffer(FILE_BYTES)
		file.close()
	_inventory = _checked_inventory(bytes) if bytes.size() == FILE_BYTES else null
	_root = root if _inventory != null else ""
	return _inventory != null


static func _checked_inventory(bytes: PackedByteArray) -> Inventory:
	# A same-size replacement can share its timestamp with the original.
	# Compare the whole packet before reusing the immutable catalog.
	_lock.lock()
	var known: Inventory = _shared.get_ref() if _shared else null
	_lock.unlock()
	if known != null:
		return known if bytes == known.packet else null
	if Integrity.digest(bytes) != SHA:
		return null
	var value: Variant = JSON.parse_string(bytes.get_string_from_utf8())
	if (not value is Dictionary or value.get("schema") != SCHEMA or not value.get("pictures") is Array
			or not value.get("recalls") is Array):
		return null
	# This shared interlude has an original replay slot but no event CG.
	# Keep all existing card positions and favourite keys stable.
	var coda := _shared_interlude(value.pictures)
	if coda.is_empty():
		return null
	value.recalls.append(coda)
	var entries := {}
	var rows: Array[Dictionary] = []
	var flags := {}
	for row: Variant in value.pictures + value.recalls:
		if (not row is Dictionary or not row.get("id") is String or row.id.is_empty() or entries.has(row.id)
				or row.get("kind") not in KINDS or not row.get("label") is String
				or not _valid_image(row.get("image")) or not row.get("routes") is Array
				or not row.get("gates") is Array or not row.get("visits") is Array):
			return null
		if row.kind == "recall" and (row.get("source") not in SOURCES or not row.get("scene") is String):
			return null
		entries[row.id] = row
		rows.append(row)
		for gate: Array in row.gates:
			if row.kind == "cg" and gate.size() == 2 and gate[0] == "ot_flags":
				flags.get_or_add(int(gate[1]), []).append(row)
			gate.make_read_only()
		# The pinned schema has just these nested containers. Seal them
		# here instead of walking every scalar in the catalog a second time.
		row.gates.make_read_only()
		row.routes.make_read_only()
		row.visits.make_read_only()
		if row.has("sources"):
			row.sources.make_read_only()
		if row.has("title_gate"):
			row.title_gate.make_read_only()
		if not row.image.is_read_only():
			row.image.size.make_read_only()
			row.image.make_read_only()
		row.make_read_only()
	rows.make_read_only()
	for bucket: Array in flags.values():
		bucket.make_read_only()
	flags.make_read_only()
	entries.make_read_only()
	var inventory := Inventory.new()
	inventory.rows = rows
	inventory.entries = entries
	inventory.flags = flags
	inventory.packet = bytes
	_lock.lock()
	known = _shared.get_ref() if _shared else null
	if known == null:
		_shared = weakref(inventory)
	_lock.unlock()
	return inventory if known == null else known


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
	if _inventory == null:
		return []
	return _inventory.rows.duplicate(false)


func ot_pictures(flag: int) -> Array:
	return _inventory.flags.get(flag, []) if _inventory else []


# A picture can have multiple independent unlocks. Inspect only the other
# gates rather than copying the complete player profile for each receipt.
static func other_picture_gate(row: Dictionary, profile: Dictionary, flag: int) -> bool:
	for gate: Array in row.gates:
		if gate.size() != 2 or (gate[0] == "ot_flags" and int(gate[1]) == flag):
			continue
		if _flag(profile, gate[0], int(gate[1])):
			return true
	return false


func recall(id: String) -> Dictionary:
	if _inventory == null:
		return {}
	var found: Dictionary = _inventory.entries.get(id, {})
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
	if bytes.is_empty() or Integrity.digest(bytes) != image.sha256:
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
