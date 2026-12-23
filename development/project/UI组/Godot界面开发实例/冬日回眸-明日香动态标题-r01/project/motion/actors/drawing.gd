extends SubViewport
## Native, premultiplied local canvas. A pose change replaces this canvas
## in one step. No part ever receives an opacity, angle or trajectory cue.

const IO := preload("res://motion/asset_io.gd")
const Components := preload("res://motion/actors/components.gd")
const Face := preload("res://motion/faces/face.gd")
const Body := preload("res://motion/actors/body.gd")
var id := ""
var pose := ""
var actor := ""
var outfit := ""
var camera := ""
var body: Dictionary
var native: Vector2
var pivot: Vector2
var zoom: float
var face := Face.new()
var animated := false
var facial := false
var recipe := ""
var region := Rect2()
var error := ""
var _sprite: Sprite2D
var _raw: Sprite2D


func setup(row: Dictionary, data: Dictionary, prepared: Image = null) -> bool:
	id = str(row.get("id", ""))
	if id.is_empty() or not row.get("eligible", false) or not data.get("eligible", true):
		error = "unavailable"
		return false
	actor = str(data.get("actor", row.get("actor", "")))
	outfit = str(data.get("outfit", row.get("outfit", "")))
	camera = str(data.get("camera", row.get("camera", "")))
	pose = str(data.get("pose_id", data.get("pose", row.get("pose", ""))))
	body = data.get("body", {})
	disable_3d = true
	use_hdr_2d = false
	transparent_bg = true
	gui_disable_input = true
	canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
	render_target_update_mode = SubViewport.UPDATE_DISABLED
	if not _compose(row, prepared):
		error = "invalid_composition" if row.has("recipe_id") else "missing_image"
		return false
	size = Vector2i(native)
	var registered := Body.accepts(body, native)
	if registered:
		pivot = Body.xy(body.pivot)
		zoom = float(body.scale)
	else:
		pivot = Vector2(native.x * 0.5, native.y)
		zoom = minf(1420.0 / native.x, 1020.0 / native.y)
		error = "unregistered_body"
		return true
	if data.get("quality") == "static" or row.get("quality") == "static":
		error = "static_profile"
		return true
	animated = true
	var features: Dictionary = data.get("facial", {}).duplicate()
	if _sprite and not features.is_empty():
		features.id = id
		region = _face_region(features)
		facial = face.bind(_sprite, features, native)
		if facial:
			_raw = Sprite2D.new()
			_raw.centered = false
			_raw.texture = _sprite.texture
			_raw.hide()
			add_child(_raw)
			move_child(_raw, _sprite.get_index() + 1)
	return true


func _compose(row: Dictionary, prepared: Image) -> bool:
	# A flattened drawing wins over any provenance-only parts list.
	var flat := not str(row.get("file", "")).is_empty()
	var parts: Array = [row] if flat else row.get("parts", [])
	if parts.is_empty():
		return false
	if not flat and parts[0].get("op", "") == "base":
		var merged := Components.compose(row)
		if not merged:
			return false
		recipe = str(row.get("recipe_id", ""))
		native = Vector2(merged.get_size())
		_sprite = Sprite2D.new()
		_sprite.centered = false
		_sprite.texture = ImageTexture.create_from_image(merged)
		add_child(_sprite)
		return true
	if not flat:
		var extent: Array = body.get("size", row.get("size", []))
		if extent.size() != 2:
			return false
		native = Body.xy(extent)
	for part: Dictionary in parts:
		if part.get("eligible") != true or str(part.get("file", "")).is_empty():
			return false
		if not flat and part.get("op", "layer") != "layer":
			return false
		var texture: Texture2D = ImageTexture.create_from_image(prepared) if flat and prepared else IO.texture(part)
		if not texture:
			return false
		if flat:
			native = texture.get_size()
		var layer := Sprite2D.new()
		layer.centered = false
		layer.texture = texture
		layer.position = Vector2.ZERO if flat else Body.xy(part.get("offset", [0, 0]))
		add_child(layer)
		if layer.position == Vector2.ZERO and texture.get_size() == native:
			if flat or part.get("face_source", false):
				_sprite = layer
	return native.x > 0.0 and native.y > 0.0


func _face_region(features: Dictionary) -> Rect2:
	# Take a padded union of the actual eyebrows, eyelids and mouth only.
	var rect := Rect2()
	var areas: Array = [features.get("mouth", {}).get("rect", [])]
	for eye: Dictionary in features.get("eyes", []):
		areas.append(eye.get("brow", []))
		areas.append(eye.get("rect", []))
	for area: Array in areas:
		if area.size() == 4:
			var box := Rect2(area[0], area[1], area[2], area[3])
			if box.has_area():
				rect = rect.merge(box) if rect.has_area() else box
	if not rect.has_area():
		return rect
	var pad := clampf((Body.xy(body.neck).y - Body.xy(body.head).y) * 0.14, 6.0, 40.0)
	return rect.grow(pad).intersection(Rect2(Vector2.ZERO, native))


func is_pose(other: Variant) -> bool:
	return not actor.is_empty() and not pose.is_empty() and not outfit.is_empty() \
		and actor == other.actor and outfit == other.outfit and camera == other.camera and pose == other.pose


func present(p: Dictionary, original: bool) -> void:
	if facial:
		_sprite.visible = not original
		_raw.visible = original
		if not original:
			face.apply_frame(p)
	render_target_update_mode = SubViewport.UPDATE_ONCE
