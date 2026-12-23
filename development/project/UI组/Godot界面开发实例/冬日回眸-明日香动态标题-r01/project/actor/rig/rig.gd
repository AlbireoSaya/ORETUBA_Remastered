extends Node2D
## A single registered portrait carries the active drawing and facial patch.
## Both endpoint textures are resident, but only one drawing is ever rendered.
const Sheet := preload("res://actor/rig/sheet.gd")
const Display := preload("res://actor/rig/sleeves.gdshader")
const Face := preload("res://actor/face/face.gd")
const ZOOM := 0.94
const ORIGIN := Vector2(720, 1081) - Vector2(456, 1082) * ZOOM
var _sheet := Sheet.new()
var _view: SubViewport
var _face: Face
var _portrait: Sprite2D
var _poses: Array[Texture2D] = []
var _layer: Node2D
var _ink: Node2D
var _display: ShaderMaterial
var _raised := false


func setup() -> void:
	if _view != null:
		return
	_view = SubViewport.new()
	_view.name = "Uniform"
	_view.size = Vector2i(Sheet.SIZE)
	_view.disable_3d = true
	_view.use_hdr_2d = false
	_view.transparent_bg = true
	_view.gui_disable_input = true
	_view.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
	_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(_view)
	_face = Face.new()
	_view.add_child(_face)
	_face.setup(0)
	_portrait = _face.get_node("Portrait") as Sprite2D
	_poses.append(_portrait.texture)
	_poses.append(load(Face.SOURCES[1]) as Texture2D)

	_layer = Node2D.new()
	_layer.name = "UniformMesh"
	_layer.position = ORIGIN
	_layer.scale = Vector2.ONE * ZOOM
	_layer.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_layer.texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_display = ShaderMaterial.new()
	_display.shader = Display
	_display.set_shader_parameter("portrait", _view.get_texture())
	_display.set_shader_parameter("cells", Sheet.CELLS)
	_layer.material = _display
	_layer.draw.connect(_paint)
	add_child(_layer)
	_ink = Node2D.new()
	_ink.name = "Joints"
	_ink.position = ORIGIN
	_ink.scale = Vector2.ONE * ZOOM
	_ink.draw.connect(_guides)
	_ink.hide()
	add_child(_ink)


func apply_frame(p: Dictionary) -> void:
	var raised := float(p.get("pose_mix", p.get("pose", 0))) >= 0.5
	if raised != _raised:
		_raised = raised
		_portrait.texture = _poses[int(raised)]
	_face.apply_frame(p)
	_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	_sheet.sample(p, _raised)
	_layer.queue_redraw()
	_ink.visible = bool(p.get("wire", false))
	_display.set_shader_parameter("wire", _ink.visible)
	if _ink.visible:
		_ink.queue_redraw()


func _paint() -> void:
	RenderingServer.canvas_item_add_triangle_array(_layer.get_canvas_item(), _sheet.indices,
		_sheet.points, PackedColorArray([Color.WHITE]), _sheet.uv,
		PackedInt32Array(), PackedFloat32Array(), _view.get_texture().get_rid())


func offset_at(_pose_index: int, src: Vector2) -> Vector2:
	return _sheet.offset_at(src)


func stage_at(_pose_index: int, src: Vector2) -> Vector2:
	return ORIGIN + (src + _sheet.offset_at(src)) * ZOOM


func _guides() -> void:
	var pivots := [Sheet.NECK, Vector2(304,458), Vector2(675,438), Vector2(405,595),
		Vector2(456,850), Vector2(273,153), Vector2(631,111)]
	_chain([pivots[1], pivots[0], pivots[2]], 0.80)
	_chain([pivots[0], pivots[3], pivots[4]], 0.80)
	if _raised:
		pivots.append_array([Vector2(490,365), Vector2(512,519), Vector2(534,563), Vector2(660,776)])
		_chain([pivots[2], pivots[10], pivots[9], pivots[8], pivots[7]], 0.86)
		_chain([pivots[1], Vector2(253,744), Vector2(192,969)], 0.86)
	for pt: Vector2 in pivots:
		_ink.draw_arc(pt + _sheet.offset_at(pt), 6.2, 0.0, TAU, 24, Color(1,0.71,0.20), 2.0, true)


func _chain(joints: Array, alpha: float) -> void:
	var path := PackedVector2Array()
	for pt: Vector2 in joints:
		path.append(pt + _sheet.offset_at(pt))
	_ink.draw_polyline(path, Color(1.0, 0.64, 0.12, alpha), 1.9, true)
