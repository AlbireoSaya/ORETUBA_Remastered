extends RefCounted
const FastTables := preload("res://fast/extra.gd")
## Recover a missing legacy image from its proven original source rendition.
## The legacy step still owns placement, timing and route behavior.
const FILE := "presentation-otr-aya-picture-projections-r01.json"
const FILE_SHA := "da4a09f5a1b1b61ea9b8b9eca4e09620b0835de695f3027396d3de0417b4c19e"
const SCHEMA := "wingless-otr-aya-picture-projections/1"
const TREE := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"

var _root := ""
var _pins: Dictionary = {}

func _load(root: String, image_sha: String) -> void:
	if root == _root:
		return
	_root = root
	_pins = {}
	var path := root.path_join(FILE)
	if not FileAccess.file_exists(path):
		return
	var bytes := FileAccess.get_file_as_bytes(path)
	if FastTables.Data.sha(bytes) != FILE_SHA:
		return
	var value: Variant = FastTables.parse_bytes(bytes)
	if value is Dictionary and value.get("schema") == SCHEMA and value.get("tree_sha256") == TREE \
			and value.get("image_index_sha256") == image_sha and value.get("scenes") is Dictionary:
		_pins = value.scenes

func rebind(row: Dictionary, loc: Dictionary, wanted: Dictionary, catalog) -> Dictionary:
	if loc.get("source") != "OTR" or row.get("status") != "staged" or row.get("kind") != "image" \
			or row.get("operation") != "file" or row.has("native_dependency") or row.has("image_selection_request"):
		return {}
	var ref: Dictionary = row.get("reference", {})
	var scene: String = loc.get("scene", "")
	var step: String = loc.get("step", "")
	if ref.get("source") != "OTR" or ref.get("scene") != scene or ref.get("step_id") != step:
		return {}
	_load(catalog.root, catalog.picture_library_sha256())
	var pin: Dictionary = _pins.get(scene, {}).get(step, {})
	if pin.is_empty() or pin.get("operation") != row.operation or pin.get("old_reason") != row.get("reason") \
			or pin.get("product_asset") != ref.get("product_asset") or pin.get("product_asset") != wanted.get("product_asset") \
			or row.get("files", {}).size() != 1 or pin.get("old_uri") != row.files.get("main") \
			or not catalog.physical_path(pin.old_uri).is_empty():
		return {}
	var request: Dictionary = pin.request
	if wanted.has("role") and wanted.get("role") != request.role:
		return {}
	var admitted: Dictionary = catalog.picture_selection(request, {"original_site_admitted":true})
	var rendition: Dictionary = admitted.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if rendition.get("target_id") != pin.target \
			or parts.map(func(part: Dictionary) -> String: return part.get("sha256", "")) != pin.parts_sha256 \
			or catalog.picture_selection_texture(admitted) == null:
		return {}
	var detail := {"asset_key":request.asset_key, "source_site":request.site,
		"source_record_sha256":pin.source_record_sha256, "proof":pin.proof}
	return row.merged({"image_selection_request":request, "aya_picture_projection":detail,
		"reason":"otr_exact_original_picture_legacy_projection"}, true)
