extends RefCounted

const MARKER := "exact_product_actor_recipe"
const MediaAddress := preload("res://formal/media_address.gd")
const CANVAS := [1920, 1080]
const RASTER := [810, 998]
const OTA_CARRY_PARENT := {"14_5d":"14_5c", "14_6a0":"14_5c", "14_6a1":"14_5c", "14_6a2":"14_5c",
	"14_6a3":"14_5c", "14_6b":"14_5c", "42_5":"42_4"}


static func matches_dispatch(row: Dictionary, location: Dictionary, wanted: Dictionary,
		kind: String, native: bool) -> bool:
	var proof: Variant = row.get(MARKER)
	var reference: Dictionary = row.get("reference", {})
	return (kind == "image" and not native and valid_recipe(row)
		and row.get("reason") == "explicit_product_fallback" and row.get("status") == "staged"
		and row.get("kind") == "image" and reference.get("priority") == "production_fallback"
		and proof.source == location.get("source") and proof.source == reference.get("source")
		and proof.scene == location.get("scene") and proof.scene == reference.get("scene")
		and proof.step == location.get("step") and proof.step == reference.get("step_id")
		and proof.product_asset == wanted.get("product_asset") and proof.product_asset == reference.get("product_asset"))


static func restore(catalog, asset: Dictionary, layer: Dictionary, reference: Dictionary, slot: String) -> Dictionary:
	var source: Variant = reference.get("source")
	var scene: Variant = reference.get("scene")
	if catalog.picture_library_status() != "active" or source not in ["OT", "OTA"] or not scene is String:
		return asset
	var geometry: Variant = asset.get("geometry")
	if (asset.get("operation") != "file" or not geometry is Dictionary or geometry.size() != 1
			or not same_numbers(geometry.get("raster_size"), RASTER)
			or asset.get("runtime_binding") != null or asset.has("image_selection_request") or asset.has(MARKER)
			or not same_numbers(layer.get("canvas"), CANVAS)):
		return asset
	var files: Variant = asset.get("files")
	if not files is Dictionary or files.size() != 1:
		return asset
	var digest := uri_sha(files.get("main"))
	var rect: Variant = layer.get("rect")
	if digest.is_empty() or not rect is Array or rect.size() != 4:
		return asset
	var updated := _saved_scope(catalog, source, scene, reference, digest, rect, slot)
	if updated.is_empty() and source == "OTA" and OTA_CARRY_PARENT.has(scene):
		updated = _saved_scope(catalog, source, OTA_CARRY_PARENT[scene], reference, digest, rect, slot)
	return updated if not updated.is_empty() else asset


static func _saved_scope(catalog, source: String, producer_scene: String, reference: Dictionary,
		digest: String, rect: Array, slot: String) -> Dictionary:
	var updated: Dictionary = {}
	for steps: Array in catalog._scene(source, producer_scene).values():
		for row: Dictionary in steps:
			var proof: Variant = row.get(MARKER)
			if (not proof is Dictionary or proof.get("old_sha256") != digest or not integral(proof.get("slot"))
					or slot not in [str(int(proof.slot)), str(float(proof.slot))]
					or not same_numbers(rect.slice(2), proof.get("source_size", []))):
				continue
			if reference.get("scene") != producer_scene and not _saved_carry(proof, reference):
				continue
			var location := {"source":source,"scene":producer_scene,"step":proof.get("step")}
			if not matches_dispatch(row, location, {"product_asset":proof.get("product_asset")}, "image", false):
				return {}
			var descriptor: Dictionary = catalog.descriptor(row)
			if updated.is_empty():
				updated = descriptor
			elif updated.files != descriptor.files or updated.geometry != descriptor.geometry:
				return {}
	return updated


static func _saved_carry(proof: Dictionary, reference: Dictionary) -> bool:
	for target: Dictionary in proof.get("saved_carry", []):
		if target.scene == reference.get("scene") and reference.get("step") in target.steps:
			return true
	return false


static func texture(catalog, asset: Dictionary) -> Texture2D:
	if not valid_recipe(asset):
		return null
	var proof: Dictionary = asset[MARKER]
	var location := {"source":proof.source, "scene":proof.scene, "step":proof.step}
	var actual: Dictionary = catalog.find(location, {"product_asset":proof.product_asset}, "image")
	if actual.get(MARKER) != proof or actual.get("files") != asset.files or actual.get("geometry") != asset.geometry:
		return null
	var store = catalog._pictures
	var parts: Dictionary = {}
	for role: String in ["base", "patch"]:
		var available: Dictionary = store.canonical_part(uri_sha(asset.files[role]))
		if available.is_empty():
			return null
		parts[role] = available
	var region: Array = asset.geometry.patch_rect
	if (not same_numbers(parts.base.raster_size, RASTER)
			or not same_numbers(parts.patch.raster_size, [region[2] - region[0], region[3] - region[1]])):
		return null
	return store.part_texture(parts, "replace_rgba", region)


static func valid_recipe(row: Dictionary) -> bool:
	var proof: Variant = row.get(MARKER)
	var files: Variant = row.get("files")
	var geometry: Variant = row.get("geometry")
	if (row.get("operation") != "replace_rgba" or row.get("runtime_binding") != null
			or not proof is Dictionary or not files is Dictionary or files.size() != 2
			or not geometry is Dictionary or geometry.size() != 2
			or not same_numbers(geometry.get("raster_size"), RASTER)
			or uri_sha(files.get("base")).is_empty() or uri_sha(files.get("patch")).is_empty()):
		return false
	var rect: Variant = geometry.get("patch_rect")
	if not rect is Array or rect.size() != 4:
		return false
	for bound: Variant in rect:
		if not integral(bound):
			return false
	var slot: Variant = proof.get("slot")
	var actor: Variant = proof.get("product_asset")
	var source: Variant = proof.get("source")
	var scene: Variant = proof.get("scene")
	var step: Variant = proof.get("step")
	var site: Variant = proof.get("original_stage_site")
	var size: Variant = proof.get("source_size")
	return (rect[0] >= 0 and rect[1] >= 0 and rect[2] > rect[0] and rect[3] > rect[1]
		and rect[2] <= RASTER[0] and rect[3] <= RASTER[1]
		and digest_ok(proof.get("old_sha256")) and digest_ok(proof.get("approved_rgba8_sha256"))
		and source in ["OT", "OTA"] and scene is String and not scene.is_empty()
		and (source != "OT" or scene == "s04_12a.sob") and step is String and site is String
		and site.begins_with("stage[") and step.ends_with(":"+site) and step.begins_with("g08:"+source.to_lower()+"_")
		and actor is String and actor.begins_with("legacy_game:story_assets/chr__aki02") and actor.ends_with(".png")
		and integral(slot) and slot >= 0 and slot < 5 and same_numbers(proof.get("canvas"), CANVAS)
		and size is Array and size.size() == 2 and integral(size[0]) and integral(size[1]) and size[0] > 0 and size[1] > 0)


static func integral(x: Variant) -> bool:
	return (x is int or x is float) and is_finite(float(x)) and floor(float(x)) == float(x)


static func same_numbers(found: Variant, expected: Array) -> bool:
	if not found is Array or found.size() != expected.size():
		return false
	for i: int in range(expected.size()):
		if not integral(found[i]) or int(found[i]) != int(expected[i]):
			return false
	return true


static func uri_sha(value: Variant) -> String:
	if not value is String:
		return ""
	var h: String = MediaAddress.suffix(value).get_file().get_basename()
	return h if digest_ok(h) and value == "res://media/%s/%s.png" % [h.left(2), h] else ""


static func digest_ok(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number(false) and value == value.to_lower()
