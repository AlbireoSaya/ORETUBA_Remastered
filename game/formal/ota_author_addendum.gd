extends RefCounted
## The author addendum may refine four verified consumers. Its audit never grants runtime admission.

const LEAF := "OTA_场稿语义补表-r02.json"
const RECEIPT := "ota-author-r02-verification.json"
const LEAF_SHA := "9ff84df54947c28dfa7ccd389714e89f52ffb74a3875bea75fbd343d1032f62b"
const SOURCE_ZIP_SHA := "fc62ddcdf0008009d588feabd7e8cb48ce4b6b6f791a73b5bc0f8bbcd388c812"
const AUTHOR_ZIP_SHA := "6f3518ec193258a5601c9f12a5e81c965ab2e00013fdc78c0988d34b7f74c216"
const BASE_MANIFEST_SHA := "bc41552563c262275ab58e3ba0c4b319dff0d8f7f886e9cca6a36aab5da9b7ca"
const RECEIPT_SCHEMA := "wingless-ota-author-r02-verification/1"

static var _pages: Dictionary = {}
static var _voices: Dictionary = {}
static var _menus: Dictionary = {}
static var _staff: Dictionary = {}
static var _verified := false


static func configure(directory: String, manifest_path: String) -> Dictionary:
	_verified = false
	_pages = {}
	_voices = {}
	_menus = {}
	_staff = {}
	var leaf := directory.path_join(LEAF)
	var receipt_path := directory.path_join(RECEIPT)
	var has_leaf := FileAccess.file_exists(leaf)
	var has_receipt := FileAccess.file_exists(receipt_path)
	if not has_leaf and not has_receipt:
		return {"ok": true, "active": false}
	if not has_leaf or not has_receipt or not FileAccess.file_exists(manifest_path):
		return _fail("作者 OTA r02 补表、校验回执或累计场表缺失。")
	if FileAccess.get_sha256(leaf) != LEAF_SHA or FileAccess.get_sha256(manifest_path) != BASE_MANIFEST_SHA:
		return _fail("作者 OTA r02 补表指纹或累计 r01 场表指纹不符。")
	var parser := JSON.new()
	if parser.parse(FileAccess.get_file_as_string(receipt_path)) != OK:
		return _fail("作者 OTA r02 校验回执格式错误。")
	var receipt: Variant = parser.data
	if not receipt is Dictionary or not is_same(receipt.get("schema", RECEIPT_SCHEMA), RECEIPT_SCHEMA) \
			or not is_same(receipt.get("base_zip_sha256"), SOURCE_ZIP_SHA) \
			or not is_same(receipt.get("author_zip_sha256"), AUTHOR_ZIP_SHA) \
			or not is_same(receipt.get("base_manifest_sha256"), BASE_MANIFEST_SHA) \
			or not is_same(receipt.get("leaf_sha256"), LEAF_SHA):
		return _fail("作者 OTA r02 校验回执的归档和基线身份不符。")
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(leaf))
	if not data is Dictionary or data.get("schema") != "ota-semantic-addendum/1" \
			or data.get("base_zip_sha256") != SOURCE_ZIP_SHA or data.get("base_manifest_sha256") != BASE_MANIFEST_SHA:
		return _fail("作者 OTA r02 补表的内置基线身份不符。")
	var pages := _index(data.get("page_targets"), 2, "original_target")
	var voices := _index(data.get("voiced_prompts"), 2)
	var menus := _index(data.get("menu_read_marks"), 20)
	var staff_table: Variant = data.get("staff_roll")
	if pages.is_empty() or voices.is_empty() or menus.is_empty() or not staff_table is Dictionary:
		return _fail("作者 OTA r02 补表的四类用点数或作用域不符。")
	_pages = pages
	_voices = voices
	_menus = menus
	_staff = staff_table
	_verified = true
	return {"ok": true, "active": true}


static func active() -> bool:
	return _verified


static func page(scene: String) -> Dictionary:
	return _pages.get(scene, {}).duplicate(true)


static func voice(scene: String) -> Dictionary:
	return _voices.get(scene, {}).duplicate(true)


static func menu(scene: String) -> Dictionary:
	return _menus.get(scene, {}).duplicate(true)


static func staff() -> Dictionary:
	return _staff.duplicate(true)


static func menu_slot(scene: String, menu_id: String, pc: int, old_record_sha: String) -> int:
	var declared: Dictionary = _menus.get(scene, {})
	if menu_id.is_empty() or declared.get("menu_id") != menu_id:
		return -1
	for mark: Dictionary in declared.get("read_marks", []):
		var origin: Dictionary = mark.get("original", {})
		if (origin.get("coordinate") == "TOB_FILE" and origin.get("scene") == scene and origin.get("opcode") == 12
				and origin.get("offset") == pc and origin.get("record_sha256") == old_record_sha):
			return int(mark["slot"])
	return -1


static func _index(rows: Variant, expected_count: int, parent := "") -> Dictionary:
	if not rows is Array or rows.size() != expected_count:
		return {}
	var result := {}
	for row: Variant in rows:
		if not row is Dictionary:
			return {}
		var locating: Variant = row if parent.is_empty() else row.get(parent)
		if not locating is Dictionary:
			return {}
		var scene: Variant = locating.get("scene")
		if not scene is String or scene.is_empty() or result.has(scene):
			return {}
		result[scene] = row
	return result


static func _fail(reason: String) -> Dictionary:
	return {"ok": false, "active": false, "error": reason}
