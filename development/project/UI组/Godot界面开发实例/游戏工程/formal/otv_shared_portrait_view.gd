extends RefCounted
## A source-attested Vita canvas over one registered HD portrait.

const GATE := "otv_shared_native_portrait_view"


static func allows(row: Dictionary, context: Dictionary) -> bool:
	var request: Dictionary = row.get("request", {})
	var recipe: Variant = row.get("otv_native_view")
	return (request.get("source") == "OTV"
		and request.get("role") in ["character_pose", "character_staged_pose"]
		and row.get("gate_policy", {}).get("requires_original_gate") == true
		and recipe is Dictionary and recipe.get("original_png_sha256") is String
		and recipe["original_png_sha256"].length() == 64
		and context.get("otv_original_png_sha256") == recipe["original_png_sha256"]
		and _same_canvas(context.get("otv_original_canvas"), recipe.get("native_size"))
		and _areas(row).size() == 2)


static func apply(texture: Texture2D, row: Dictionary) -> Texture2D:
	var rects := _areas(row)
	if rects.size() != 2 or not Rect2(Vector2.ZERO, texture.get_size()).encloses(rects[0]):
		return null
	var view := AtlasTexture.new()
	view.atlas = texture
	view.region = rects[0]
	view.margin = rects[1]
	view.filter_clip = true
	return view


static func _areas(row: Dictionary) -> Array[Rect2]:
	var recipe: Variant = row.get("otv_native_view")
	var rendition: Dictionary = row.get("rendition", {})
	var parts: Variant = rendition.get("parts")
	if not recipe is Dictionary or not parts is Array:
		return []
	var main: Dictionary
	match rendition.get("operation"):
		"file":
			if parts.size() != 1 or not parts[0] is Dictionary or parts[0].get("role") != "main":
				return []
			main = parts[0]
		"replace_rgba":
			if parts.size() != 2 or not parts[0] is Dictionary or not parts[1] is Dictionary:
				return []
			if parts[0].get("role") != "base" or parts[1].get("role") != "patch" or parts[1].get("sha256") != recipe.get("donor_patch_sha256"):
				return []
			var original_rect: Variant = rendition.get("composition", {}).get("patch_rect")
			if not original_rect is Array or original_rect != recipe.get("donor_patch_rect"):
				return []
			main = parts[0]
		_:
			return []
	if main.get("sha256") != recipe.get("donor_png_sha256"):
		return []
	var raw_margin: Variant = recipe.get("raster_margin_xywh")
	if not raw_margin is Array or raw_margin.size() != 4:
		return []
	var margin_position := _vector(raw_margin.slice(0, 2))
	var margin_size := _vector(raw_margin.slice(2, 4))
	if not margin_position.is_finite() or not margin_size.is_finite():
		return []
	var margin := Rect2(margin_position, margin_size)
	var native_size := _vector(recipe.get("native_size"))
	var region := _rect(recipe.get("raster_region_xywh"))
	var physical := _vector(main.get("raster_size"))
	if (not native_size.is_finite() or min(native_size.x, native_size.y) <= 0
			or not physical.is_finite() or not region.has_area()
			or min(margin.size.x, margin.size.y) < 0.0 or margin.position.x < 0.0 or margin.position.y < 0.0
			or margin.position.x > margin.size.x + 1.0 or margin.position.y > margin.size.y + 1.0
			or not Rect2(Vector2.ZERO, physical).encloses(region)):
		return []
	var viewport := region.size + margin.size
	# AtlasTexture exposes its resulting dimensions as signed 32-bit integers.
	if (not viewport.is_finite() or max(viewport.x, viewport.y) >= 2147483648.0
			or min(viewport.x / native_size.x, viewport.y / native_size.y) <= 1.0):
		return []
	return [region, margin]


static func _same_canvas(a: Variant, b: Variant) -> bool:
	var x := _vector(a)
	var y := _vector(b)
	return x.is_finite() and x == y and min(x.x, x.y) > 0


static func _rect(v: Variant) -> Rect2:
	if not v is Array or v.size() != 4:
		return Rect2()
	var position := _vector(v.slice(0, 2))
	var size := _vector(v.slice(2, 4))
	return Rect2(position, size) if position.is_finite() and size.is_finite() else Rect2()


static func _vector(v: Variant) -> Vector2:
	if not v is Array or v.size() != 2:
		return Vector2(INF, INF)
	for n in v:
		if not (n is int or n is float) or not is_finite(float(n)):
			return Vector2(INF, INF)
	return Vector2(v[0], v[1])
