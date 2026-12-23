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
		bounds = bounds.grow(0.32*maxf(bounds.size.x,bounds.size.y)+3.0)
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
