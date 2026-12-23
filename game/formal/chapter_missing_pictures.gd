extends RefCounted
## Pre-dispatch OT snapshots may still reference the exact r17 image or its
## base/patch pair. This is the last resort after the normal picture lookup.
## No path, placement or composition mode comes from the untrusted save.
const Recipes := preload("res://formal/chapter_picture_recipes.gd")

static func texture(catalog, asset: Dictionary) -> Texture2D:
	var files: Variant = asset.get("files")
	if not files is Dictionary:
		return null
	var uri: Variant = files.get("main", files.get("base"))
	if not uri is String or not Recipes.BY_URI.has(uri):
		return null
	for recipe: Dictionary in Recipes.BY_URI[uri]:
		if not _same(asset, recipe.asset):
			continue
		if catalog.picture_library_status() != "active":
			return null
		var parts := {}
		for role: String in recipe.parts:
			var pin: Dictionary = recipe.parts[role]
			var path: String = catalog.root.path_join("chapter-entry/pictures/%s.png" % pin.sha)
			var part: Dictionary = catalog.verified_picture_part(path, pin.sha, pin.bytes, pin.size)
			if part.is_empty():
				return null
			parts[role] = part
		return catalog._pictures.part_texture(parts, recipe.asset.operation, recipe.asset.geometry.get("patch_rect"))
	return null


# The packed chapter bank and text saves can use different numeric types.
# Check all keys, lengths and scalar values, including the optional effect.
static func _same(actual: Variant, expected: Variant) -> bool:
	if expected is Dictionary:
		if not actual is Dictionary or actual.size() != expected.size():
			return false
		for key: String in expected:
			if not actual.has(key) or not _same(actual[key], expected[key]):
				return false
		return true
	if expected is Array:
		if not actual is Array or actual.size() != expected.size():
			return false
		for i in expected.size():
			if not _same(actual[i], expected[i]):
				return false
		return true
	if expected is int or expected is float:
		return (actual is int or actual is float) and actual == expected
	return typeof(actual) == typeof(expected) and actual == expected
