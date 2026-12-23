extends RefCounted
## Some old chapter bookmarks retain a plain single-sprite file from before
## the dispatch sidecar. Never convert a modern selection or a compound art
## recipe to this form. The same original PNG already lives in the library.
const Pins := preload("res://formal/legacy_ot_portrait_pin.gd")

static func part(catalog, asset: Dictionary, sha: String) -> Dictionary:
	if not Pins.PINS.has(sha) or asset.get("operation") != "file":
		return {}
	var pin: Dictionary = Pins.PINS[sha]
	var path := "%s/%s.png" % [sha.left(2), sha]
	if not asset.get("files") is Dictionary or asset.files != {"main":"res://media/" + path}:
		return {}
	if asset.has("ot_portrait_effect_word"):
		if not pin.allow_five or asset.ot_portrait_effect_word != 5 or asset.size() != 4:
			return {}
	elif asset.size() != 3:
		return {}
	if not asset.get("geometry") is Dictionary:
		return {}
	var geometry := {
		"native_size": pin.size, "native_origin": pin.origin, "raster_size": pin.size,
		"native_bindings": {"elg_type": 1, "elg_bpp": 32, "elg_offset_x": pin.origin[0], "elg_offset_y": pin.origin[1]},
	}
	# The legacy Variant saves also contain float-encoded integer coordinates.
	# Explicit numeric tests exclude strings, NaNs and booleans.
	if asset.geometry.size() != geometry.size() or not asset.geometry.get("native_bindings") is Dictionary:
		return {}
	for field: String in ["native_size", "native_origin", "raster_size"]:
		var value: Variant = asset.geometry.get(field)
		if not value is Array or value.size() != 2:
			return {}
		for index in 2:
			if not _same(value[index],geometry[field][index]):
				return {}
	var saved: Dictionary = asset.geometry.native_bindings
	if saved.size() != geometry.native_bindings.size():
		return {}
	for key: String in geometry.native_bindings:
		if not _same(saved.get(key),geometry.native_bindings[key]):
			return {}
	return catalog.verified_source_picture_part("objects/"+path, sha, pin.bytes, pin.size)

static func _same(value: Variant, expected: int) -> bool:
	return (value is int or value is float) and value == expected
