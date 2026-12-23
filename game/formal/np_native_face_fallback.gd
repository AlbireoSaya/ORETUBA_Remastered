extends RefCounted
## Native-size registered faces rendered from the same approved raster.

const SCHEMA := "wingless-np-original-sd-face-from-same-recipe/1"
const FULL_SCHEMA := "wingless-np-original-sd-face-from-same-recipe/2"
const LEGACY_HD_USES := ["717159", "717165", "717166", "717170"]
const NATIVE_CANVAS := Vector2i(1280, 720)
const MASTER_RASTER := Vector2i(1936, 1089)
const NATIVE_CROP := Rect2i(480, 0, 400, 380)
const BRANCHES := ["ordinary_slot_fallback", "explicit_binding"]

var _catalog: Object
var _rows: Dictionary = {}
var _masks: Dictionary = {}
var _textures: Dictionary = {}
var _nodes: Dictionary = {}


func configure(catalog: Object, input: Variant) -> void:
	_catalog = catalog
	_rows = {}
	_masks = {}
	_textures.clear()
	_nodes.clear()
	if not input is Dictionary or not input.get("rows") is Dictionary or not input.get("masks") is Dictionary:
		return
	var legacy: bool = input.get("schema") == SCHEMA and input.rows.size() == 4 and input.masks.size() == 2
	var full: bool = input.get("schema") == FULL_SCHEMA and input.rows.size() == 267 and input.masks.size() == 19
	if not legacy and not full:
		return
	_rows = input.rows
	_masks = input.masks
	for key: String in _rows:
		_nodes.get_or_add(_rows[key].snapshot.node, []).append(key)


func has_use(use_id: Variant) -> bool:
	return ((use_id is int or use_id is float) and is_finite(use_id) and float(use_id) == float(int(use_id))
		and _rows.has(str(int(use_id))))


func protects_snapshot(face: Dictionary) -> bool:
	var high: bool = face.get("status") == "displayed_highres"
	for use: Variant in [face.get("use_id"), face.get("material_use_id")]:
		if has_use(use) and (not high or str(int(use)) in LEGACY_HD_USES):
			return true
	var at_node: Array = _nodes.get(face.get("node"), [])
	if not high:
		return not at_node.is_empty()
	for use: String in at_node:
		if use in LEGACY_HD_USES:
			return true
	return false


func _same_integers(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for i: int in range(expected.size()):
		if not (actual[i] is int or actual[i] is float) or float(actual[i]) != float(expected[i]):
			return false
	return true


func valid_snapshot(face: Dictionary, request: Dictionary, picture: Dictionary) -> bool:
	var status: Variant = face.get("status")
	if status not in ["displayed_highres", "displayed_original"]:
		# A failed lookup can have a use ID without owning a displayed texture.
		return not face.has("highres") and not face.has("source_canonical_id")
	var use: Variant = face.get("use_id")
	if not has_use(use):
		return false
	var expected: Dictionary = _rows[str(int(use))]
	if (use != request.get("use_id")
			or face.get("material_use_id") != use or face.get("node") != expected.snapshot.node
			or face.get("node") != request.get("node") or face.get("asset_key") != request.get("asset_key")
			or request.get("role") != "synchronized_face_crop" or picture != expected.request
			or face.get("alias") != expected.alias or face.get("speaker_sha") != expected.speaker
			or face.get("original_branch") not in BRANCHES
			or not _same_integers(face.get("bounds"), [0, 416, 320, 304])
			or request.get("canonical_id") != expected.source_canonical_id):
		return false
	var canonical: Variant = face.get("source_canonical_id")
	if not canonical is String:
		return false
	if status == "displayed_original":
		return face.get("highres") == false and face.get("highres") is bool and canonical == expected.source_canonical_id
	return (face.get("highres") == true and face.get("highres") is bool
		and face.get("original_branch") == expected.snapshot.hd_branch
		and request.get("conditional_hd", {}).get("highres_canonical_id") == expected.snapshot.current_canonical_id
		and canonical in [expected.snapshot.current_canonical_id, expected.snapshot.old_canonical_id]
		and not _verified_selection(picture, expected).is_empty())


func _eligible(row: Dictionary, expected: Dictionary, native: Array, context: Dictionary, request: Dictionary) -> bool:
	var owner: Variant = context.get("verified_native_face")
	if (expected.is_empty() or not owner is Dictionary or context.get("original_site_admitted") != true
			or context.get("original_gate_accepted") != false or context.get("face_overlay_selector") != 0
			or context.get("active_key") != request.get("asset_key") or context.get("active_rgba") != expected.get("rgba")
			or request != expected.get("request") or not _same_integers(expected.get("native_crop"), [480, 0, 400, 380])
			or not _same_integers(native, [480, 0, 400, 380]) or row.get("selection_status") != "selected_original"
			or row.get("role") != "synchronized_face_crop" or row.get("operation") != "file"
			or row.get("canonical_id") != expected.get("source_canonical_id")
			or not _same_integers(row.get("geometry", {}).get("native_size"), [1280, 720])):
		return false
	var registered: Variant = owner.get("registration")
	return (registered is Array and registered.size() >= 2 and registered[0] == expected.registration_code
		and registered[1] == NATIVE_CROP.size.y and owner.get("speaker") == expected.speaker
		and owner.get("alias") == expected.alias and owner.get("member_sha") == expected.raw_member
		and owner.get("branch") in BRANCHES)


func _verified_selection(request: Dictionary, expected: Dictionary) -> Dictionary:
	var high: Dictionary = _catalog.picture_selection_record(request)
	var render: Dictionary = high.get("rendition", {})
	if (high.get("request") != request or high.get("status") != "admitted_rendition"
			or high.get("composition_before_crop") != expected.get("composition_before_crop", true)
			or render.get("operation") != expected.get("rendition_operation", "replace_rgba")
			or render.get("target_id") != expected.highres_target_id or render.get("parts") != expected.rendition_parts):
		return {}
	if expected.has("rendition_composition") and (render.get("composition") != expected.rendition_composition
			or high.get("source_crop") != expected.source_crop):
		return {}
	return high


func crop(row: Dictionary, native: Array, context: Dictionary, request: Dictionary) -> AtlasTexture:
	var expected: Dictionary = _rows.get(str(int(row.get("use_id", -1))), {})
	if not _eligible(row, expected, native, context, request):
		return null
	var high := _verified_selection(request, expected)
	if high.is_empty():
		return null
	var mask: Dictionary = _masks.get(expected.alpha_mask, {})
	if (mask.get("pixels") != NATIVE_CROP.size.x * NATIVE_CROP.size.y
			or mask.get("alpha_sha256") != expected.alpha_mask or not mask.get("deflate_base64") is String):
		return null
	var cache_key: String = expected.highres_target_id + "/" + expected.alpha_mask
	var face: Texture2D = _textures.get(cache_key)
	if face == null:
		var full: Texture2D = _catalog.picture_selection_texture(high)
		face = _derive(full, mask)
		if face == null:
			return null
		if _textures.size() >= 8:
			_textures.erase(_textures.keys().front())
		_textures[cache_key] = face
	var atlas := AtlasTexture.new()
	atlas.atlas = face
	atlas.region = Rect2(Vector2.ZERO, Vector2(NATIVE_CROP.size))
	atlas.filter_clip = true
	return atlas


func _derive(full: Texture2D, mask: Dictionary) -> ImageTexture:
	if full == null or full.get_size() != Vector2(MASTER_RASTER):
		return null
	var alpha := Marshalls.base64_to_raw(mask.deflate_base64).decompress(int(mask.pixels), FileAccess.COMPRESSION_DEFLATE)
	if alpha.size() != int(mask.pixels):
		return null
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(alpha)
	if hash.finish().hex_encode() != mask.alpha_sha256:
		return null
	var image := full.get_image()
	if image == null:
		return null
	var source := image.duplicate() as Image
	source.convert(Image.FORMAT_RGBA8)
	source.resize(NATIVE_CANVAS.x, NATIVE_CANVAS.y, Image.INTERPOLATE_LANCZOS)
	var local := source.get_region(NATIVE_CROP)
	var rgba := local.get_data()
	for i: int in range(alpha.size()):
		rgba[i * 4 + 3] = alpha[i]
	local.set_data(NATIVE_CROP.size.x, NATIVE_CROP.size.y, false, Image.FORMAT_RGBA8, rgba)
	return ImageTexture.create_from_image(local)
