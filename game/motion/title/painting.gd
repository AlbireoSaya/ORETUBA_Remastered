extends Control
## One page in the same 1440 x 1080 plane as the formal Artwork.
## Only an admitted page can start preparation. The parent stays on its
## static artwork until the offscreen layer has drawn its first frame.

const Timeline := preload("res://motion/title/timeline.gd")
const Scenes := preload("res://motion/title/scenes.gd")
const PAGE := Vector2(1440, 1080)
const PLANE := Vector2(800, 600)
const PERSONAL := ["routes/locks", "routes/eyes", "routes/body", "routes/light"]
const ENSEMBLE := ["routes/group", "routes/group_body", "routes/group_air"]
const SUMMER := ["summer/summer", "pose/summer_pose", "air/summer_air"]
const WINTER := ["hair/hair", "face/face", "pose/pose", "air/air"]

var _clock := Timeline.new()
var _page := ""
var _files: Array
var _art: Texture2D
var _textures: Dictionary
var _mix: SubViewport
var _source: Node2D
var _sprite: Sprite2D
var _canvas: Node2D
var _layers: Array[Node2D] = []
var _body: Node2D
var _air: Node2D
var _partial: Node2D
var _step := 0
var _priming := false
var _primed := false


func setup(id: String, textures: Dictionary) -> void:
	name = "MotionPainting"
	hide()
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	size = PAGE
	scale = Vector2.ONE * (8.0 / 9.0)
	_page = id
	_textures = textures
	_art = textures[Scenes.paths(id)[0]]
	match id:
		"asu21": _files = SUMMER
		"asu20": _files = WINTER
		"tl2_bg1": _files = ENSEMBLE
		_: _files = PERSONAL
	_mix = SubViewport.new()
	_mix.name = "Painting"
	_mix.size = Vector2i(_art.get_size())
	_mix.disable_3d = true
	_mix.use_hdr_2d = false
	_mix.gui_disable_input = true
	_mix.transparent_bg = false
	_mix.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
	_mix.render_target_update_mode = SubViewport.UPDATE_DISABLED
	add_child(_mix)
	_source = Node2D.new()
	_source.scale = _art.get_size() / PLANE
	_source.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_mix.add_child(_source)
	_sprite = Sprite2D.new()
	_sprite.centered = false
	_sprite.texture = _art
	_sprite.scale = PLANE / _art.get_size()
	_source.add_child(_sprite)
	_canvas = Node2D.new()
	_canvas.scale = PAGE / PLANE
	_canvas.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	add_child(_canvas)


func _begin_part(key: String) -> bool:
	var path := "res://motion/title/" + key + ".gd"
	if not ResourceLoader.exists(path, "GDScript"):
		return false
	var code := load(path) as GDScript
	if code == null or not code.can_instantiate():
		return false
	var part := code.new() as Node2D
	if part == null:
		return false
	if not part.has_method("setup") or not part.has_method("apply_frame"):
		part.free()
		return false
	part.name = key.get_file()
	var tex := _art
	if _step == _files.size() - 2:
		_body = part
		_canvas.add_child(part)
		tex = _mix.get_texture()
	elif _step == _files.size() - 1:
		_air = part
		_canvas.add_child(part)
	else:
		_layers.append(part)
		_source.add_child(part)
	match key:
		"summer/summer": part.call("setup", tex, _textures)
		"routes/eyes": part.call("setup", tex, _page, _textures)
		"routes/group_body": part.call("setup", tex, _art)
		_:
			if key.begins_with("routes/"):
				part.call("setup", tex, _page)
			else:
				part.call("setup", tex)
	if part.has_method("build_step"):
		_partial = part
	return true


# Negative means failure, zero preparing, one ready for an atomic commit.
# Yield between mesh strips and individual source leaves. No deferred job
# owns the painting, so changing the selection can discard it immediately.
func prepare() -> int:
	if _primed:
		return 1
	if _priming:
		return 0
	var limit := Time.get_ticks_usec() + 2500
	while _step < _files.size():
		if _partial == null and not _begin_part(_files[_step]):
			return -1
		if _partial != null:
			var result := int(_partial.call("build_step"))
			if result < 0:
				return -1
			if result > 0:
				_partial = null
		if _partial == null:
			_step += 1
		if Time.get_ticks_usec() >= limit:
			return 0
	if _page == "asu21":
		var plate := _air.call("leaf_plate") as Texture2D
		if plate == null:
			return -1
		_sprite.texture = plate
		_layers[0].call("set_leaf_source", plate, true)
	_textures = {}
	_priming = true
	tick(0.0, false)
	RenderingServer.frame_post_draw.connect(_first_draw, CONNECT_ONE_SHOT)
	return 0


func _first_draw() -> void:
	_primed = true


func tick(dt: float, over_continue: bool) -> void:
	_clock.advance(dt, over_continue)
	var p := _clock.sample(_clock.clock, dt, _page != "asu20")
	p.scene_t = _clock.clock
	p.amounts = _clock.amounts
	for layer in _layers:
		layer.call("apply_frame", p)
	_body.call("apply_frame", p)
	if _body.has_method("mouth_offset"):
		p.mouth_offset = _body.call("mouth_offset")
	_air.call("apply_frame", p)
	# The UI still renders at the engine rate. Only update this expensive
	# composition for actual animation samples, including the initial one.
	_mix.render_target_update_mode = SubViewport.UPDATE_ONCE


func time_seconds() -> float:
	return _clock.clock


func retire() -> void:
	hide()
	if RenderingServer.frame_post_draw.is_connected(_first_draw):
		RenderingServer.frame_post_draw.disconnect(_first_draw)
	_mix.render_target_update_mode = SubViewport.UPDATE_DISABLED
	_textures = {}
	_art = null
	queue_free()
