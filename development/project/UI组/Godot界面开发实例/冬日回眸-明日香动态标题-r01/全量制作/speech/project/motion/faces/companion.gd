extends RefCounted
## Native eye strips only. The coordinates in lids.json carry no file paths.
## Lookup checks the approved catalogue again before the texture enters a shader.

const IO := preload("res://motion/asset_io.gd")
const Components := preload("res://motion/actors/components.gd")
const PAIRS := "res://motion/faces/lids.json"
const CATALOG := "res://motion/catalog/index.json"
static var _loaded := false
static var _pairs := {}
static var _rows := {}


static func _load_rows() -> void:
	if _loaded:
		return
	_loaded = true
	if not FileAccess.file_exists(PAIRS) or not FileAccess.file_exists(CATALOG):
		return
	var pairs: Variant = JSON.parse_string(FileAccess.get_file_as_string(PAIRS))
	var records: Variant = JSON.parse_string(FileAccess.get_file_as_string(CATALOG))
	if not pairs is Dictionary or not records is Dictionary:
		return
	_pairs = pairs
	for item in records.get("portraits",[]):
		if item.get("eligible") == true and (not str(item.get("file","")).is_empty() or item.has("recipe_id")):
			_rows[item.id] = item
			for alias in item.get("alias_ids",[]):
				_rows[alias] = item


static func fringe(id: String, eye: int) -> int:
	if id.is_empty():
		return 0
	_load_rows()
	var pair: Array = _pairs.get(id,[])
	if pair.size() != 6 or pair[5].size() <= eye:
		return 0
	return int(pair[5][eye])


static func bind_material(material: ShaderMaterial, face: Dictionary, size: Vector2) -> String:
	_load_rows()
	var id := str(face.get("id",""))
	var pair: Array = _pairs.get(id,[])
	if pair.size() != 6 or not _rows.has(id) or not _rows.has(pair[0]):
		return ""
	var source: Dictionary = _rows[id]
	var other: Dictionary = _rows[pair[0]]
	if source.actor_id != other.actor_id or source.actor_id == "":
		return ""
	var dimensions: Array = source.get("size",[])
	if dimensions.size() != 2 or Vector2(dimensions[0],dimensions[1]) != size:
		return ""
	var scale := float(pair[1])
	var shift := Vector2(pair[2],pair[3])
	if not shift.is_finite() or not is_finite(scale) or scale < 0.47 or scale > 2.10:
		return ""
	var window := Rect2()
	for eye in face.get("eyes",[]):
		if not eye.get("visible",false):
			continue
		if not eye.get("blink",false) or eye.get("closed",false):
			return ""
		var r: Array = eye.rect
		var bounds := Rect2(Vector2(r[0],r[1])*scale + shift,Vector2(r[2],r[3])*scale)
		bounds = bounds.grow((0.71 if id.begins_with("portrait:kaz04") else 0.32)*maxf(bounds.size.x,bounds.size.y)+3.0)
		window = window.merge(bounds) if window.has_area() else bounds
	if not window.has_area():
		return ""
	var heights: Array = pair[4]
	if heights.is_empty() or heights.size() > 2:
		return ""
	var arch := Vector2(float(heights.front()),float(heights.back()))
	if not arch.is_finite() or minf(arch.x,arch.y) < 0.18 or maxf(arch.x,arch.y) > 1.05:
		return ""
	var art := Components.compose(other) if other.has("recipe_id") else IO.image(other)
	if not art:
		return ""
	var box := Rect2i(Vector2i(window.position.floor()),Vector2i(window.size.ceil())+Vector2i(1,1))
	box = box.intersection(Rect2i(Vector2i.ZERO,art.get_size()))
	if not box.has_area():
		return ""
	var mapped := shift-Vector2(box.position)
	# The material owns just this region until the corresponding drawing is freed.
	material.set_shader_parameter(&"motion_closed",ImageTexture.create_from_image(art.get_region(box)))
	material.set_shader_parameter(&"motion_closed_size",Vector2(box.size))
	material.set_shader_parameter(&"motion_closed_map",Vector3(scale,mapped.x,mapped.y))
	material.set_shader_parameter(&"motion_closed_arch",arch)
	var glasses := str(source.get("outfit","")).contains("眼镜")
	material.set_shader_parameter(&"motion_glasses",glasses)
	return str(pair[0])


# Some low-brow closures include the frown crossing the front locks.
# A second, same-head strip supplies only the locks below the current brow.
# No paths come from this data, and neither eye box may leave the donor.
static func bind_cover(material: ShaderMaterial, face: Dictionary, size: Vector2, spec: Array) -> String:
	if spec.size() != 4:
		return ""
	var id := str(face.get("id",""))
	var peer := str(spec[0])
	var ref := str(spec[3])
	var pair: Array = _pairs.get(id,[])
	if pair.size() != 6 or pair[0] != ref or not _rows.has(id) or not _rows.has(peer) or not _rows.has(ref):
		return ""
	var src: Dictionary = _rows[id]
	var companion: Dictionary = _rows[ref]
	var cover: Dictionary = _rows[peer]
	if peer == ref or id != src.id or peer != cover.id or ref != companion.id:
		return ""
	if src.actor_id == "" or src.actor_id != cover.actor_id or src.actor_id != companion.actor_id:
		return ""
	if str(cover.get("sha256","")) != spec[1] or str(spec[1]).length() != 64:
		return ""
	if str(src.get("sha256",src.get("recipe_id",""))) != spec[2] or str(spec[2]).length() != 64:
		return ""
	if size != Vector2(src["size"][0],src["size"][1]):
		return ""
	if str(src.outfit).contains("眼镜") or str(cover.outfit).contains("眼镜"):
		return ""
	var limit := Rect2(Vector2.ZERO,Vector2(cover["size"][0],cover["size"][1]))
	var zoom := float(pair[1])
	var offset := Vector2(pair[2],pair[3])
	# Only these two registered pairs have a different canvas for the fringe.
	# Convert the primary canvas to the peer's coordinates before clipping.
	if ref == "portrait:asu01n" and peer == "portrait:asu01a":
		if id not in ["portrait:asu01", "portrait:asu01g", "portrait:extra_asu_026_v307",
				"portrait:extra_asu_027_v302", "portrait:extra_asu_027_v303", "portrait:extra_asu_027_v312",
				"portrait:extra_asu_027_v316", "portrait:extra_asu_028_v299", "portrait:extra_asu_030_v87",
				"portrait:extra_asu_031", "portrait:extra_asu_032_v297", "portrait:extra_asu_032_v300",
				"portrait:extra_asu_032_v306", "portrait:extra_asu_032_v310"]:
			return ""
		if companion.get("sha256","") != "790a04ddbfa6f477ac65a3155f7cb6c40d1be69f92eeec643978948dbc8c479b":
			return ""
		if spec[1] != "e29672bca394d99b519ef369cc7d1eb8fceeab28564b1a2d56610c3786c2900e":
			return ""
		zoom *= 1.1784034
		offset = offset*1.1784034+Vector2(857.5630568,102.1105)
	elif ref == "portrait:yuu02m" and peer == "portrait:yuu02a":
		if id != "portrait:yuu02" or companion.get("sha256","") != "336413bcab807feeadfa31aefb8413628fedc5eddafbafaad4130678cd755cdf":
			return ""
		if spec[1] != "4ff053228fa8e55ddf883107916cde700f77d44fc7da1698b1d259f190879183":
			return ""
		zoom *= 0.83364073836
		offset = offset*0.83364073836+Vector2(-667.39420995,22.58324424)
	elif cover["size"] != companion["size"]:
		return ""
	elif ref in ["portrait:asu_b15l","portrait:asu_d30x","portrait:asu_d15x"]:
		offset.y -= 0.5
	if not offset.is_finite() or not is_finite(zoom) or zoom < 0.47 or zoom > 2.1:
		return ""
	var window := Rect2()
	for eye in face.get("eyes",[]):
		if not eye.get("visible",false):
			continue
		var v: Array = eye.rect
		var region := Rect2(Vector2(v[0],v[1])*zoom+offset,Vector2(v[2],v[3])*zoom)
		if not region.has_area() or not limit.encloses(region):
			return ""
		region.size.y *= 0.56
		region = region.grow(maxf(v[2],v[3])*zoom*0.39+3.0)
		window = window.merge(region) if window.has_area() else region
	if not window.has_area():
		return ""
	var source := IO.image(cover)
	if not source or Vector2(source.get_size()) != limit.size:
		return ""
	var box := Rect2i(Vector2i(window.position.floor()),Vector2i(window.size.ceil())+Vector2i(1,1))
	box = box.intersection(Rect2i(Vector2i.ZERO,source.get_size()))
	if not box.has_area():
		return ""
	material.set_shader_parameter(&"motion_cover",ImageTexture.create_from_image(source.get_region(box)))
	material.set_shader_parameter(&"motion_cover_size",Vector2(box.size))
	var mapped := offset-Vector2(box.position)
	material.set_shader_parameter(&"motion_cover_map",Vector3(zoom,mapped.x,mapped.y))
	return peer
