extends RefCounted
const FastSound := preload("res://fast/sound.gd")
const Reuse := preload("res://formal/portrait_reuse.gd")

const GRAPH_SHA := "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"
const Common := preload("res://formal/presentation_catalog.gd")

var _catalog: Object
var _extra_root := ""
var _rows: Dictionary = {}
var _face_rows: Dictionary = {}
var _original_face_assets: Dictionary = {}
var _print_rows: Dictionary = {}
var retired_portrait_rows: Dictionary = {}
var retired_portrait_face_ids: Dictionary = {}
const NATIVE_FACE_FILE := "native-face-r18.json"
const NATIVE_FACE_SHA := "56af2d6364e818e2b1dd1e56688907c3a1e76e5cee0486e2e1026058af202f78"
const NATIVE_FACE_FULL_FILE := "native-face-267.json"
const NATIVE_FACE_FULL_SHA := "e76c61400510957923f5d052673a34429d3d32917a943cb8b9ff93a0e95ed903"
var _native_face_fallback := preload("res://formal/np_native_face_fallback.gd").new()
var _original_expression: RefCounted


## The data-only index may be decoded off the main thread. Its use still
## requires the currently installed library and matching external index.
static func read_opening_index() -> Dictionary:
	return preload("res://formal/presentation_snapshot.gd").read_dictionary(
		"res://formal/np_r18_media_index.json",
		"c92e7b124d5a338c276564a756a7db93dece12559d835b052d7ad36112baee54", 370658, 5668520)


func configure(catalog: Object, opening_index: Dictionary = {}) -> void:
	_catalog = catalog
	_original_expression = _catalog.np_original_expression
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--np-r10-media-root="):
			var requested := arg.trim_prefix("--np-r10-media-root=")
			if requested.is_absolute_path():
				_extra_root = requested.simplify_path()
	if _extra_root.is_empty():
		var resource_base := ProjectSettings.globalize_path("res://").trim_suffix("/").trim_suffix("\\")
		var host_base := OS.get_executable_path().get_base_dir() if OS.has_feature("template") else resource_base.get_base_dir()
		_extra_root = host_base.path_join("np-media")
	var index := _extra_root.path_join("index.json")
	if FileAccess.file_exists(index):
		var library_sha: String = _catalog.picture_library_sha256()
		var paired: bool = Common.PAIRED_PORTRAIT_BUNDLES.has(library_sha)
		var fingerprint := FileAccess.get_sha256(index)
		if not Common.portrait_sidecar_matches(library_sha, "np", fingerprint):
			return
		var input: Variant = opening_index if paired and fingerprint == Common.R18_NP_SHA else {}
		if input.is_empty():
			input = JSON.parse_string(FileAccess.get_file_as_string(index))
		if input is Dictionary and input.get("schema") == "np-r10-media/1" and input.get("graph_sha256") == GRAPH_SHA \
				and input.get("by_use_id") is Dictionary:
			_rows = input.by_use_id
			if paired and fingerprint == Common.R18_NP_SHA:
				_catalog.configure_np_original_expression(_extra_root, "5324508a76aef270626962641eaca7997f3eda5573ea317700c2ee2e4b968ed1")
			_native_face_fallback.configure(_catalog, {})
			if paired and library_sha in [Common.R24_LIBRARY_SHA, Common.SIX_ASU_LIBRARY_SHA, Common.R27_LIBRARY_SHA, Common.R28_LIBRARY_SHA, Common.NP_THREE_FACE_LIBRARY_SHA] and fingerprint == Common.R18_NP_SHA:
				var face_path := _extra_root.path_join(NATIVE_FACE_FILE)
				if FileAccess.file_exists(face_path) and FileAccess.get_sha256(face_path) == NATIVE_FACE_SHA:
					_native_face_fallback.configure(_catalog, JSON.parse_string(FileAccess.get_file_as_string(face_path)))
			if paired and library_sha in [Common.SIX_ASU_LIBRARY_SHA, Common.R27_LIBRARY_SHA, Common.R28_LIBRARY_SHA, Common.NP_THREE_FACE_LIBRARY_SHA] and fingerprint == Common.R18_NP_SHA:
				var full_path := _extra_root.path_join(NATIVE_FACE_FULL_FILE)
				if FileAccess.file_exists(full_path) and FileAccess.get_sha256(full_path) == NATIVE_FACE_FULL_SHA:
					_native_face_fallback.configure(_catalog, JSON.parse_string(FileAccess.get_file_as_string(full_path)))
			if paired and input.get("retired_portrait_rows") is Dictionary:
				retired_portrait_rows = input["retired_portrait_rows"]
			if paired and input.get("retired_portrait_face_ids") is Dictionary:
				retired_portrait_face_ids = input["retired_portrait_face_ids"]
			_print_rows = input.get("by_print_node", {})
			for row: Dictionary in _rows.values():
				if row.get("role") in ["synchronized_face_crop", "synchronized_face_choice"]:
					var rows: Array = _face_rows.get_or_add(row["node"], [])
					rows.append(row)
				if row.get("role") == "synchronized_face_crop" and row.get("selection_status") == "selected_original":
					var key: String = row["asset_key"]
					var earlier: Dictionary = _original_face_assets.get(key, {})
					if earlier.is_empty() or earlier.get("canonical_id") == row.get("canonical_id"):
						_original_face_assets[key] = row


func material(use_id: int) -> Dictionary:
	return _rows.get(str(use_id), {})


func face_rows(node: String, line: Dictionary) -> Array:
	var anchor: Dictionary = _print_rows.get(node, {})
	if anchor.is_empty() or anchor.get("cn_sha256") != line.get("cn_sha256") \
			or anchor.get("seq") != line.get("seq") or anchor.get("scene") != line.get("scene"):
		return []
	return _face_rows.get(node, [])


func protected_face_snapshot(face: Dictionary) -> bool:
	return _native_face_fallback.protects_snapshot(face)


func valid_protected_face_snapshot(face: Dictionary) -> bool:
	var use: Variant = face.get("use_id")
	var request: Dictionary = material(int(use)) if _native_face_fallback.has_use(use) else {}
	return _native_face_fallback.valid_snapshot(face, request, _picture_request(request))


func original_face_asset(source_key: String) -> Dictionary:
	return _original_face_assets.get(source_key, {})


func face_selection_record(row: Dictionary) -> Dictionary:
	return _catalog.picture_selection_record(_picture_request(row))


func face_crop(row: Dictionary, native: Array, use_highres: bool, context: Dictionary = {}) -> Texture2D:
	if _original_expression.owns_material(row):
		return null if use_highres else _original_expression.face(row, native, context.get("original_expression", {}))
	var contract: Dictionary = row.get("conditional_hd", {})
	var rect := native
	var sheet: Texture2D
	if use_highres:
		var request := _picture_request(row)
		var record: Dictionary = _catalog.picture_selection_record(request)
		var admitted: Dictionary = _catalog.picture_selection(request, context)
		var expected: Array = contract.get("highres_region", {}).get("source_rect_raster_exact", [])
		if not record.is_empty():
			if admitted.get("status") != "admitted_rendition":
				return null
			var crop: Dictionary = admitted.get("source_crop", {})
			if admitted.get("gate_policy", {}).get("kind") == "np_active_original_raster_zero_overlay":
				expected = _check_scaled_crop(crop, native, row.get("geometry", {}).get("native_size", []))
			elif (admitted.get("composition_before_crop") != (admitted.get("rendition", {}).get("operation") == "replace_rgba")
					or crop.get("source_rect_raster_exact") != expected):
				return null
			sheet = _catalog.picture_selection_texture(admitted)
			var raster: Variant = crop.get("raster_size")
			if sheet == null or not raster is Array or raster.size() != 2 or sheet.get_size() != Vector2(raster[0], raster[1]):
				return null
		else:
			var composition: Dictionary = contract.get("composition", {})
			sheet = texture(row.merged({"canonical_id": contract.get("highres_canonical_id"),
				"selection_status": "selected_hd", "operation": contract.get("operation"),
				"parts": contract.get("parts", []), "geometry": composition}, true))
		rect = expected
	else:
		sheet = texture(row)
		if sheet == null:
			return _native_face_fallback.crop(row, native, context, _picture_request(row))
	if sheet == null or rect.size() != 4:
		return null
	var region := Rect2(float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3]))
	if not region.has_area() or not Rect2(Vector2.ZERO, sheet.get_size()).encloses(region):
		return null
	if use_highres:
		var shown := Reuse.display(_catalog._pictures,_picture_request(row),sheet)
		if shown != sheet:
			var region_view := preload("res://formal/np_original_expression_region.gd").new(shown,region)
			region_view.set_meta("_reuse_key",row.asset_key)
			return region_view
	var atlas := AtlasTexture.new()
	atlas.atlas = sheet
	atlas.region = region
	atlas.filter_clip = true
	return atlas


static func _check_scaled_crop(crop: Dictionary, native: Array, canvas: Array) -> Array:
	var raster: Variant = crop.get("raster_size")
	var exact: Variant = crop.get("source_rect_raster_exact")
	var logical: Variant = crop.get("logical_crop_size")
	if (native.size() != 4 or canvas.size() != 2 or canvas[0] != 1280 or canvas[1] != 720
			or not raster is Array or raster.size() != 2 or not exact is Array or exact.size() != 4
			or not logical is Array or logical.size() != 2 or logical[0] != native[2] or logical[1] != native[3]
			or crop.get("render_scale_to_apply_again") != false or raster[0] * canvas[1] != raster[1] * canvas[0]):
		return []
	for i: int in range(4):
		if not is_equal_approx(float(exact[i]), float(native[i]) * float(raster[0]) / float(canvas[0])):
			return []
	return exact


func physical(part: Dictionary) -> Dictionary:
	var relative: String = part.get("relative_path", part.get("path", ""))
	var sha: String = part.get("byte_sha256", part.get("sha256", ""))
	if sha.length() != 64 or not sha.is_valid_hex_number() or sha != sha.to_lower():
		return {}
	var extension := relative.get_extension()
	if extension not in ["png", "jpg", "ogg", "wav", "mp4"] \
			or relative != "objects/%s/%s.%s" % [sha.left(2), sha, extension]:
		return {}
	var path: String = _catalog.physical_path("res://media/" + relative.trim_prefix("objects/"))
	if path.is_empty():
		path = _extra_root.path_join(relative)
	var image: Variant = part.get("image")
	var raster: Variant = image.get("size") if image is Dictionary else null
	var verified: Dictionary = _catalog.verified_picture_part(path, sha, part.get("bytes"), raster)
	if not verified.is_empty():
		verified["byte_sha256"] = verified["sha256"]
	return verified


func audio(row: Dictionary) -> Dictionary:
	var parts: Array = row.get("parts", [])
	if row.get("kind") != "audio" or row.get("selection_status") != "selected_original" or parts.size() != 1:
		return {}
	var file := physical(parts[0])
	if file.is_empty():
		return {}
	var path: String = file.path
	var stream: AudioStream
	if path.begins_with("res://") and ResourceLoader.exists(path):
		stream = ResourceLoader.load(path) as AudioStream
	elif path.get_extension() == "ogg":
		stream = FastSound.stream(path)
	elif path.get_extension() == "wav":
		stream = AudioStreamWAV.load_from_file(path)
	return file.merged({"stream": stream}) if stream != null else {}


func texture(row: Dictionary) -> Texture2D:
	var canonical: Variant = row.get("canonical_id")
	if row.get("kind") != "image" or not canonical is String or canonical.is_empty() \
			or row.get("selection_status") not in ["selected_original", "selected_hd"]:
		return null
	if _original_expression.owns_material(row):
		return _original_expression.body(row)
	if row.get("role") not in ["synchronized_face_crop", "synchronized_face_choice"]:
		var admitted: Dictionary = _catalog.picture_selection(_picture_request(row), {"original_site_admitted": true})
		if not admitted.is_empty():
			var selected: Texture2D = _catalog.picture_selection_texture(admitted)
			if selected != null:
				return Reuse.display(_catalog._pictures,_picture_request(row),selected)
	var parts: Array = row.get("parts", [])
	if parts.size() not in [1, 2]:
		return null
	var physical_parts := {}
	for part: Dictionary in parts:
		var verified := physical(part)
		if verified.is_empty() or physical_parts.has(part.get("part")):
			return null
		physical_parts[part["part"]] = verified
	var geometry: Dictionary = row.get("geometry", {})
	var operation: String = row.get("operation", "file")
	if operation == "replace_rgba" and geometry.get("composition") != "replace_rgba_without_alpha_blend":
		return null
	return _catalog.picture_parts_texture(physical_parts, operation, geometry.get("patch_rect"))


func canvas_texture(row: Dictionary, original_size: Vector2i) -> Texture2D:
	var native: Variant = row.get("geometry", {}).get("native_size")
	if not native is Array or native.size() != 2 or Vector2i(int(native[0]), int(native[1])) != original_size:
		return null
	var pick: Dictionary = _catalog.picture_selection(_picture_request(row), {"original_site_admitted": true})
	if pick.is_empty():
		var fallback := texture(row)
		return fallback if fallback != null and Vector2i(fallback.get_size()) == original_size else null
	var rendition: Dictionary = pick.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if rendition.get("operation") != "file" or parts.size() != 1 or parts[0].get("role") != "main":
		return null
	var raster: Variant = parts[0].get("raster_size")
	if not raster is Array or raster.size() != 2:
		return null
	var physical := Vector2i(int(raster[0]), int(raster[1]))
	if physical.x < original_size.x or physical.y < original_size.y \
			or physical.x * original_size.y != physical.y * original_size.x:
		return null
	var selected: Texture2D = _catalog.picture_selection_texture(pick)
	return selected if selected != null and Vector2i(selected.get_size()) == physical else null


func _picture_request(row: Dictionary) -> Dictionary:
	return {"source": row.get("source"), "scene": row.get("scene"), "site": row.get("site"),
		"use_id": row.get("use_id"), "asset_key": row.get("asset_key"), "role": row.get("role")}
