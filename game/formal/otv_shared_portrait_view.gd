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
		and _areas(row).size() == 2
		and (not has_local_parts(row) or local_rects(row).size() > 1))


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


const EdgeDraw := preload("res://formal/otv_native_edge_draw.gd")

static func edge_rects(row: Dictionary) -> Array[Rect2]:
	var recipe: Variant = row.get("otv_native_view")
	if not recipe is Dictionary:
		return []
	var pieces: Variant = recipe.get("native_edge_parts")
	if not pieces is Array or pieces.size() not in [1, 2]:
		return []
	var canvas := _vector(recipe.get("native_size"))
	var complete := Rect2(Vector2.ZERO, canvas)
	var uv := _rect(recipe.get("edge_donor_roi_xywh"))
	if not uv.has_area() or min(uv.size.x / canvas.x, uv.size.y / canvas.y) <= 1.0:
		return []
	var result: Array[Rect2] = [uv]
	for piece: Variant in pieces:
		if not piece is Dictionary or piece.get("role") != "otv_native_original_edge":
			return []
		var rect := _rect(piece.get("logical_rect_xywh"))
		if (not complete.encloses(rect) or not rect.has_area() or rect.position != rect.position.round()
				or rect.size != rect.size.round() or rect.size != _vector(piece.get("raster_size"))):
			return []
		if rect.end.y != canvas.y or (rect.size.y > 12.0 and rect.size.x > 24.0):
			return []
		for previous in result.slice(1):
			if rect.intersects(previous):
				return []
		result.append(rect)
	return result


static func has_local_parts(row: Dictionary) -> bool:
	var recipe: Variant = row.get("otv_native_view")
	return recipe is Dictionary and (recipe.has("native_edge_parts") or recipe.has("native_detail_parts"))


static func local_parts(row: Dictionary) -> Array:
	var recipe: Dictionary = row.get("otv_native_view", {})
	var parts: Variant = recipe.get("native_detail_parts", recipe.get("native_edge_parts"))
	return parts if parts is Array else []


static func local_rects(row: Dictionary) -> Array[Rect2]:
	var recipe: Dictionary = row.get("otv_native_view", {})
	if not recipe.has("native_detail_parts"):
		return edge_rects(row)
	if recipe.has("native_edge_parts"):
		return []
	var pieces := local_parts(row)
	if pieces.size() != 1 or not pieces[0] is Dictionary or pieces[0].get("role") != "otv_native_original_detail":
		return []
	var area := _rect(pieces[0].get("logical_rect_xywh"))
	var canvas := _vector(recipe.get("native_size"))
	if (not area.has_area() or area.position != area.position.round() or area.size != area.size.round()
			or area.position.x <= 0.0 or area.position.y <= 0.0
			or area.end.x >= canvas.x or area.end.y >= canvas.y * 0.7
			or area.size.x > minf(180.0, canvas.x * 0.42) or area.size.y > minf(170.0, canvas.y * 0.3)
			or area.size != _vector(pieces[0].get("raster_size"))):
		return []
	var atlas := _areas(row)
	if atlas.size() != 2:
		return []
	var viewport := atlas[0].size + atlas[1].size
	# The already approved Atlas owns its exact apparent scale.
	var runtime_size := Vector2(Vector2i(viewport + Vector2(0.00001, 0.00001)))
	var roi := Rect2(atlas[0].position - atlas[1].position, runtime_size)
	return [roi, area]


static func local_apply(texture: Texture2D, row: Dictionary, load_part: Callable) -> Texture2D:
	var rects := local_rects(row)
	if rects.size() < 2 or _areas(row).size() != 2:
		return null
	var recipe: Dictionary = row.otv_native_view
	var parts: Array[Dictionary] = []
	for i in rects.size() - 1:
		var texture_part: Texture2D = load_part.call(local_parts(row)[i])
		if texture_part == null or texture_part.get_size() != rects[i+1].size:
			return null
		parts.append({"texture": texture_part, "rect": rects[i+1]})
	return EdgeDraw.new(Vector2i(_vector(recipe.native_size)), texture, rects[0], parts, Callable(), true)

