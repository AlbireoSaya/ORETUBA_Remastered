extends RefCounted

const MappedTexture := preload("res://formal/pc_native_portrait_texture.gd")
const OtaBan := preload("res://formal/ota_ban_native_policy.gd")
const MiyNative := preload("res://formal/miy_native_policy.gd")
const FivePcEffects := preload("res://formal/five_pc_effects.gd")
const CATALOG_FILE := "image-library/pc-native-portraits-r16.json"
const HISTORY_FILE := "image-library/pc-native-portrait-receipt-history-r17.json"
const SCHEMA := "wingless-pc-native-portraits/1"
const HISTORY_SCHEMA := "wingless-pc-native-portrait-receipt-history/1"
const MARKER := "scoped_pc_portrait"
const FORMATS := ["OT", "OTA", "OTR", "Prelude"]
const DRAW_ACTOR_ROLES := ["portrait_pose", "portrait_set", "portrait_image", "foreground_image", "character_image"]

var _rows: Dictionary
var _views: Dictionary
var _sets: Dictionary
var _old_rows: Dictionary
var _digest := ""


func configure(data_root: String, approved_digest: String, history_digest := "") -> bool:
	_rows.clear()
	_views.clear()
	_sets.clear()
	_old_rows.clear()
	_digest = ""
	var path := data_root.path_join(CATALOG_FILE)
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != approved_digest:
		return false
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("schema") != SCHEMA or not data.get("views") is Dictionary or not data.get("rows") is Array:
		return false
	var parsed: Dictionary
	for row: Dictionary in data.rows:
		var key := _key(row.get("request", {}))
		if key.is_empty() or parsed.has(key) or not data.views.has(row.get("recipe")):
			return false
		parsed[key] = row
	if not history_digest.is_empty():
		var history := _read_history(data_root, history_digest, approved_digest, parsed)
		if history.is_empty():
			return false
		_old_rows = history
	_views = data.views
	_rows = parsed
	_digest = approved_digest
	return true


func _read_history(data_root: String, pin: String, current_digest: String, active: Dictionary) -> Dictionary:
	var path := data_root.path_join(HISTORY_FILE)
	if not FileAccess.file_exists(path) or FileAccess.get_sha256(path) != pin:
		return {}
	var index: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not index is Dictionary or index.get("schema") != HISTORY_SCHEMA \
			or index.get("current_sidecar_sha256") != current_digest \
			or index.get("current_sidecar_name") != CATALOG_FILE.get_file() or not index.get("original_rows") is Array:
		return {}
	var allowed: Variant = index.get("old_catalogue_sha256s", [index.get("old_catalogue_sha256")])
	if not allowed is Array or current_digest in allowed:
		return {}
	var results := {}
	for old: Variant in index.original_rows:
		if not old is Dictionary or not old.get("old_catalogue") is String or old.old_catalogue not in allowed \
				or not old.get("request") is Dictionary or not old.get("recipe") is String:
			return {}
		var key := _key(old.request)
		var row: Dictionary = active.get(key, {})
		if key.is_empty() or row.is_empty() or old.get("original_sha256") != row.get("original_sha256") \
				or not _matches_pair(old.get("native_origin"), row.native_origin) \
				or not _matches_pair(old.get("native_size"), row.native_size):
			return {}
		var group: Dictionary = results.get_or_add(old.old_catalogue, {})
		if group.has(key):
			return {}
		group[key] = old
	return results


func admitted(request: Dictionary, sha: String, origin: Variant, size: Variant) -> Dictionary:
	if _digest.is_empty():
		return {}
	var row: Dictionary = _rows.get(_key(request), {})
	if row.is_empty() or row.get("original_sha256") != sha or not _matches_pair(origin, row.native_origin) 			or not _matches_pair(size, row.native_size):
		return {}
	return {"catalogue": _digest, "request": request.duplicate(true), "recipe": row.recipe,
		"original_sha256": sha, "native_origin": row.native_origin, "native_size": row.native_size}


func ordinary_texture(catalog, receipt: Dictionary, request: Dictionary, original_sha: String, origin: Variant,
		size: Variant, original_loader: Callable) -> Texture2D:
	if receipt.is_empty() or _digest.is_empty():
		return null
	var expected := admitted(request, original_sha, origin, size)
	if expected.is_empty() or not _accepted_receipt(receipt, expected):
		return null
	var native_size := Vector2i(_point(size))
	var recipe: Dictionary = _views[expected.recipe]
	var cache_key: String = str(expected.recipe) + ":" + original_sha
	var previous: Texture2D = _sets.get(cache_key)
	if previous != null:
		return previous
	var parts: Dictionary
	for part: Dictionary in recipe.parts:
		var verified: Dictionary = catalog.verified_source_picture_part(part.path, part.sha256, part.bytes, part.raster_size)
		if verified.is_empty():
			return null
		parts[part.role] = verified
	var full: Texture2D = catalog.picture_parts_texture(parts, recipe.operation, recipe.get("replace_rect"))
	if full == null or full.get_size() != _point(recipe.hd_size):
		return null
	var fragments: Array[Dictionary] = []
	var originals: Dictionary = recipe.fragments
	for part: Dictionary in originals.get(original_sha, []):
		var verified: Dictionary = catalog.verified_source_picture_part(part.path, part.sha256, part.bytes, part.raster_size)
		if verified.is_empty():
			return null
		var texture: Texture2D = catalog.picture_parts_texture({"main": verified}, "file")
		var region := _rect(part.rect)
		if texture == null or texture.get_size() != region.size or not Rect2(Vector2.ZERO, Vector2(native_size)).encloses(region):
			return null
		fragments.append({"texture": texture, "rect": region})
	var source_loader := original_loader
	var view := _rect(recipe.hd_rect)
	if MiyNative.may_use(request, original_sha):
		source_loader = MiyNative.synthesize.bind(full, native_size, view, fragments)
	elif FivePcEffects.matches(expected, original_sha):
		# This loader samples the same HD object, only if a CPU/rule operation needs the native grid.
		source_loader = OtaBan.synthesize.bind(full, native_size, view, fragments)
	var result := MappedTexture.new(native_size, full, view, fragments, source_loader,
		OtaBan.matches(request, original_sha))
	_sets[cache_key] = result
	return result


func _accepted_receipt(receipt: Dictionary, current: Dictionary) -> bool:
	if receipt == current:
		return true
	var stored: Variant = receipt.get("request")
	var fingerprint: Variant = receipt.get("catalogue")
	if receipt.size() != current.size() or not stored is Dictionary or not fingerprint is String:
		return false
	var key := _key(current.request)
	var previous: Dictionary = _old_rows.get(fingerprint, {}).get(key, {})
	return not previous.is_empty() and key == _key(stored) \
		and receipt.get("recipe") == previous.recipe and receipt.get("original_sha256") == previous.original_sha256 \
		and _matches_pair(receipt.get("native_origin"), previous.native_origin) \
		and _matches_pair(receipt.get("native_size"), previous.native_size)


func miy_legacy_requests(source: String, scene: String, expected_site: Variant) -> Array[Dictionary]:
	var matching: Array[Dictionary] = []
	for row: Dictionary in _rows.values():
		var request: Dictionary = row.request
		if request.get("source") == source and request.get("scene") == scene and row.get("recipe") == "miy02a" \
				and (expected_site == null or request.get("site") == expected_site) \
				and MiyNative.may_use(request, row.get("original_sha256", "")):
			matching.append(request)
	return matching


static func _key(request: Dictionary) -> String:
	if request.size() != 6 or request.get("source") not in FORMATS or request.get("role") not in DRAW_ACTOR_ROLES 			or not request.get("scene") is String or not request.get("asset_key") is String or not request.has("use_id"):
		return ""
	var site: Variant = request.get("site")
	var use_id: Variant = request["use_id"]
	if request.source == "Prelude":
		if use_id != null or not site is Dictionary or site.get("coordinate") != "CODE" or not _whole(site.get("pc")):
			return ""
		site = ["CODE", int(site.pc)]
	else:
		if not _whole(use_id) or not (_whole(site) if request.source == "OT" else site is String):
			return ""
		use_id = int(use_id)
		if request.source == "OT":
			site = int(site)
	return JSON.stringify([request.source, request.scene, site, use_id, request.asset_key, request.role])


static func _whole(value: Variant) -> bool:
	return value is int or (value is float and value == floor(value))


static func _matches_pair(pair: Variant, wanted: Array) -> bool:
	return pair is Array and pair.size() == 2 and _whole(pair[0]) and _whole(pair[1]) 		and int(pair[0]) == int(wanted[0]) and int(pair[1]) == int(wanted[1])


static func _point(pair: Array) -> Vector2:
	return Vector2(pair[0], pair[1])


static func _rect(box: Array) -> Rect2:
	return Rect2(box[0], box[1], box[2] - box[0], box[3] - box[1])
