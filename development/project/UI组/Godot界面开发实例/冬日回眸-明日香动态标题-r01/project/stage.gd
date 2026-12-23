extends Control

# One unclipped 800×600 painting. Cropping this outer Control only affects
# the short scene reveal. The internal canvas never moves relative to the art.
const PAGE := Vector2(1440.0, 1080.0)
const ART_SIZE := Vector2(800.0, 600.0)
var scene_index := 0
var entered_at := 0.0
var modules: Array[String] = []
var _layers: Array[Node2D] = []
var _composite: SubViewport
var _canvas: Node2D
var _pose: Node2D
var _air: Node2D
var _reference: Sprite2D
var _artwork: Sprite2D
var _summer_plate: Texture2D


func setup(summer: bool, art: Texture2D, route: String = "") -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	size = PAGE

	_composite = SubViewport.new()
	_composite.name = "Painting"
	_composite.size = Vector2i(art.get_size())
	_composite.disable_3d = true
	_composite.use_hdr_2d = false
	_composite.transparent_bg = false
	_composite.gui_disable_input = true
	_composite.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
	_composite.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(_composite)

	var source := Node2D.new()
	source.name = "OriginalCoordinates"
	source.scale = art.get_size() / ART_SIZE
	source.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_composite.add_child(source)
	_artwork = _sprite(source, art, "Artwork")
	var files := ["summer/summer"] if summer else ["hair/hair", "face/face"]
	var pose_file := "pose/summer_pose" if summer else "pose/pose"
	var air_file := "air/summer_air" if summer else "air/air"
	if route == "tl2_bg1":
		files = ["routes/group"]
		pose_file = "routes/group_body"
		air_file = "routes/group_air"
	elif not route.is_empty():
		files = ["routes/locks", "routes/eyes"]
		pose_file = "routes/body"
		air_file = "routes/light"
	for path: String in files:
		var layer := _component(source, path, art, route)
		if layer != null:
			_layers.append(layer)

	_canvas = Node2D.new()
	_canvas.name = "Stage"
	_canvas.scale = PAGE / ART_SIZE
	_canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(_canvas)
	var mix: Texture2D = _composite.get_texture()
	_pose = _component(_canvas, pose_file, mix, route)
	if _pose == null:
		_pose = _sprite(_canvas, mix, "UnposedComposite")
	_air = _component(_canvas, air_file, art, route)
	if route.is_empty() and summer and _air != null:
		_summer_plate = _air.call("leaf_plate")
	_reference = _sprite(_canvas, art, "Reference")
	_reference.hide()


func _sprite(parent: Node, tex: Texture2D, label: String) -> Sprite2D:
	var sprite := Sprite2D.new()
	sprite.name = label
	sprite.centered = false
	sprite.texture = tex
	sprite.scale = ART_SIZE / tex.get_size()
	parent.add_child(sprite)
	return sprite


func _component(parent: Node, path: String, art: Texture2D, route: String) -> Node2D:
	var file := "res://" + path + ".gd"
	if not ResourceLoader.exists(file):
		push_warning("Missing stage component: " + file)
		return null
	var source := load(file) as GDScript
	if source == null or not source.can_instantiate():
		push_error("Invalid stage component: " + file)
		return null
	var part: Node2D = source.new()
	part.name = path.get_file()
	parent.add_child(part)
	if route.is_empty():
		part.call("setup", art)
	else:
		part.call("setup", art, route)
	modules.append(path.get_file())
	return part


func frame(p: Dictionary, reference: bool, live: bool) -> void:
	_reference.visible = reference
	_pose.visible = not reference
	if _air != null:
		_air.visible = not reference
	if reference:
		_composite.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	_composite.render_target_update_mode = SubViewport.UPDATE_ALWAYS if live else SubViewport.UPDATE_ONCE
	if _summer_plate != null:
		var flying := float(p.get("snow",0.0)) > 0.0
		var page := _summer_plate if flying else _reference.texture
		if page != _artwork.texture:
			_artwork.texture = page
			for layer: Node2D in _layers:
				layer.call("set_leaf_source",page,flying)
	for layer: Node2D in _layers:
		layer.call("apply_frame", p)
	if _pose.has_method("apply_frame"):
		_pose.call("apply_frame", p)
	if _pose.has_method("mouth_offset"):
		p.mouth_offset = _pose.call("mouth_offset")
	if _air != null:
		_air.call("apply_frame", p)


func crop(amount: float, from_right: bool) -> void:
	var width := PAGE.x * clampf(amount, 0.0, 1.0)
	size = Vector2(width, PAGE.y)
	position.x = PAGE.x - width if from_right else 0.0
	_canvas.position.x = -position.x


func park() -> void:
	hide()
	_composite.render_target_update_mode = SubViewport.UPDATE_DISABLED
	crop(1.0, false)
