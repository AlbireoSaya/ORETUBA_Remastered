extends CanvasLayer
## One centered 4:3 coordinate system for existing controls and native presentation canvases.
const DESIGN := Vector2(1280,960)
const SideShader := preload("res://formal/ui/h12_sides.gdshader")
@onready var _first := ColorRect.new()
@onready var _last := ColorRect.new()
var _shader := ShaderMaterial.new()
var _window: Window
var _movie: Control
var _movie_parent: Control
var _restore_clip := false

static func install(root: Control) -> void:
	root.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	root.position = Vector2.ZERO
	root.size = DESIGN
	var w := root.get_window()
	if w == null or w.has_node("H12Canvas") or w.has_meta("h12_installing"):
		return
	var canvas := new()
	canvas.name = "H12Canvas"
	w.set_meta("h12_installing", true)
	w.add_child.call_deferred(canvas)

func _ready() -> void:
	_window = get_window()
	_window.remove_meta("h12_installing")
	layer = 119
	_shader.shader = SideShader
	for panel:ColorRect in [_first,_last]:
		panel.material = _shader
		panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(panel)
	_window.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	_window.size_changed.connect(_resize)
	get_tree().node_added.connect(_watch)
	for node:Node in _window.find_children("*","VideoStreamPlayer",true,false):
		_watch(node)
	_resize()

func _resize() -> void:
	var extent := _window.get_visible_rect().size
	var margin := ((extent-DESIGN)*.5).max(Vector2.ZERO)
	_window.global_canvas_transform = Transform2D(0,margin)
	if is_instance_valid(_movie):
		_expand_film()
	_first.visible = margin.x >= .5 or margin.y >= .5
	_last.visible = _first.visible
	if not _first.visible:
		return
	_shader.set_shader_parameter("inner",DESIGN / extent)
	var horizontal := margin.x > margin.y
	_first.position = -margin
	_first.size = Vector2(margin.x,extent.y) if horizontal else Vector2(extent.x,margin.y)
	_last.position = Vector2(DESIGN.x,-margin.y) if horizontal else Vector2(-margin.x,DESIGN.y)
	_last.size = _first.size

func _watch(node:Node) -> void:
	# Only real video frames expand into the wings. Source credits, stage layers,
	# fallback CGs, and the movie's non-video sequences retain the 4:3 canvas.
	if not node is VideoStreamPlayer:
		return
	var owner_node := node.get_parent()
	if not owner_node is Control or not owner_node.has_method("otr_sr05_input_ready"):
		return
	var callback := _film_visibility.bind(node)
	if not node.visibility_changed.is_connected(callback):
		node.visibility_changed.connect(callback)
		node.tree_exiting.connect(_release_film.bind(owner_node))
	if node.is_visible_in_tree() and node.stream!=null:
		_film_visibility(node)

func _film_visibility(video:VideoStreamPlayer) -> void:
	var target := video.get_parent() as Control
	if not video.is_visible_in_tree() or video.stream==null:
		_release_film(target)
		return
	if _movie == target:
		return
	if is_instance_valid(_movie):
		_release_film(_movie)
	_movie = target
	_movie_parent = target.get_parent() as Control
	if is_instance_valid(_movie_parent):
		_restore_clip = _movie_parent.clip_contents
		_movie_parent.clip_contents = false
	visible = false
	_expand_film()

func _expand_film() -> void:
	var extent := _window.get_visible_rect().size
	_movie.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_movie.position = -(extent-DESIGN)*.5
	_movie.size = extent

func _release_film(target:Control) -> void:
	if _movie!=target or target==null:
		return
	if is_instance_valid(_movie_parent):
		_movie_parent.clip_contents = _restore_clip
	_movie = null
	_movie_parent = null
	if target.is_inside_tree():
		target.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	visible = true

