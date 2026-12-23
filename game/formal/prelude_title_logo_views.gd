extends RefCounted
const FastArt := preload("res://fast/art.gd")
## Exact-bound Prelude title and studio logo views in the common image library.

const SCHEMA := "prelude-title-logo-shared-view/1"
const TITLE := "d1f88f9087a64536bbeb1f0243e4398d0f4f91252bde32acc558e5f1dc08ff87"
const TITLE2 := "41366108dadb834dd2d37c49b4b6103d49ebf0cc5810f2050bbc4f653bd95c47"
const LOGO := "ff9a1f957ea1dab848794dc9461d46e8653cd0483c6a4fa81a2581f4980921f7"

var _catalog: RefCounted
var _attest_source: Callable
var _contract: Dictionary = {}


func configure(catalog: RefCounted, leaf: String, expected_sha: String, attest_source: Callable) -> bool:
	if (not is_instance_valid(catalog) or not attest_source.is_valid() or expected_sha.length() != 64
			or FastArt.source_sha(leaf) != expected_sha):
		return false
	var raw: Variant = JSON.parse_string(FileAccess.get_file_as_string(leaf))
	if (not raw is Dictionary or raw.get("schema") != SCHEMA or raw.get("activation") != false
			or raw.get("library_sha256") != catalog.picture_library_sha256()
			or raw.get("bindings", {}).size() != 61):
		return false
	_catalog = catalog
	_attest_source = attest_source
	_contract = raw
	return true


func logo_track(context: Dictionary) -> Dictionary:
	return _contract.get("logo", {}).duplicate(true) if _logo_reached(context) else {}


func logo_view(context: Dictionary, resource: Dictionary) -> Dictionary:
	if not _logo_reached(context):
		return {}
	var index: int = int(resource.get("index", -1))
	var items: Array = _contract.logo.assets
	if index < 0 or index >= items.size() or resource != items[index]:
		return {}
	var key: String = resource.source_view_key
	var binding: Dictionary = _contract.bindings.get(key, {})
	return _texture(binding) if not binding.is_empty() else {}


func title_view(context: Dictionary, asset_key: String, row: Variant) -> Dictionary:
	var scene: Variant = context.get("scene")
	var first: bool = scene == "title.sob"
	var flags: Dictionary = context.get("flags", {})
	var g64: Variant = flags.get("64")
	if (scene not in ["title.sob", "title2.sob"] or not _whole(g64) or first != (g64 == 0)
			or not _matches(context, 1272 if first else 1216, 12952 if first else 13048, TITLE if first else TITLE2)):
		return {}
	var binding: Dictionary = _contract.bindings.get(asset_key, {})
	for use: Dictionary in binding.get("uses", []):
		if (use.get("title_scene") == scene and use.get("gmp_sha256") == context.get("gmp_sha256")
				and ((row == null and use.gmp_row == null) or (_whole(row) and use.gmp_row == row))):
			var opened := _texture(binding)
			if not opened.is_empty():
				opened["logical_rect"] = use.destination_rect
				opened["stripes"] = use.source_stripes
				opened["extra_atlas_width"] = use.extra_atlas_width
			return opened
	return {}


func _logo_reached(context: Dictionary) -> bool:
	return context.get("scene") == "logo.sob" and _matches(context, 1104, 544, LOGO)


func _matches(context: Dictionary, caller: int, pc: int, source_sha: String) -> bool:
	return (not _contract.is_empty() and context.get("source") == "Prelude" and context.get("pc") == pc
		and context.get("caller_pc") == caller and context.get("source_sha256") == source_sha
		and context.get("operation_id") is String and not context.operation_id.is_empty()
		and context.get("frame_id") is String and not context.frame_id.is_empty()
		and context.get("epoch") is String and not context.epoch.is_empty()
		and context.get("visit_id") is String and not context.visit_id.is_empty()
		and _attest_source.call(context) == true)


func _texture(binding: Dictionary) -> Dictionary:
	var part: Dictionary = binding.part
	var target: Dictionary = _catalog.verified_source_picture_part(part.path, part.sha256, part.bytes, part.raster_size)
	if target.is_empty():
		return {}
	var master: Texture2D = _catalog.picture_parts_texture({"main": target}, "file")
	if master == null:
		return {}
	var crop: Variant = binding.source_view
	var expected := Vector2i(binding.raster_size[0], binding.raster_size[1])
	var view: Texture2D = master
	var exact_crop_rgba := ""
	if crop != null:
		var rect := Rect2i(crop[0], crop[1], crop[2], crop[3])
		if rect.size != expected or not Rect2i(Vector2i.ZERO, Vector2i(master.get_size())).encloses(rect):
			return {}
		var source := FastArt.decode(target.path)
		if source == null or source.is_empty():
			return {}
		var sample := source.get_region(rect)
		sample.convert(Image.FORMAT_RGBA8)
		var hash := HashingContext.new()
		hash.start(HashingContext.HASH_SHA256)
		hash.update(sample.get_data())
		exact_crop_rgba = hash.finish().hex_encode()
		if exact_crop_rgba != binding.rgba8_sha256:
			return {}
		var atlas := AtlasTexture.new()
		atlas.atlas = master
		atlas.region = Rect2(rect)
		atlas.filter_clip = true
		view = atlas
	return {"texture": view, "source_asset_id": binding.source_asset_id, "master_sha256": part.sha256,
		"source_view": crop, "verified_crop_rgba": exact_crop_rgba, "raster_size": binding.raster_size}


func _whole(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and floorf(float(value)) == float(value)
