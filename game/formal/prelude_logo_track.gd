extends Control
## Displays audited native LAG sprite frames within the decoded 502x336
## canvas. The source owner still supplies placement and source input policy.

signal sprite_frame_presented(index: int, asset_index: int, rect: Rect2)
signal sprite_track_finished

const LOGO_SHA := "5a2b88b85579c53017f1c6f7f729a05c26b2b94930f29609c409af87e1cea967"

var _sprite: TextureRect
var _textures: Array[Texture2D] = []
var _records: Array[Dictionary] = []
var _current := -1
var _remaining_ms := 0.0
var _ready_to_start := false


func _ready() -> void:
	size = Vector2(502, 336)
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sprite = TextureRect.new()
	_sprite.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sprite.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	add_child(_sprite)
	set_process(false)


func bind_track(plan: Dictionary, approved_texture: Callable) -> bool:
	if not is_node_ready() or _ready_to_start or not approved_texture.is_valid() \
			or plan.get("source_sha256") != LOGO_SHA or plan.get("declared_canvas") != [502.0, 336.0] \
			or plan.get("frames", []).size() != 61 or plan.get("assets", []).size() != 49:
		return false
	var textures: Array[Texture2D] = []
	for item: Dictionary in plan.assets:
		if item.get("index") != textures.size() or item.get("raster", []).size() != 2:
			return false
		var texture: Variant = approved_texture.call(item)
		if not texture is Texture2D or texture.get_size() != Vector2(item.raster[0], item.raster[1]):
			return false
		textures.append(texture)
	var frames: Array[Dictionary] = []
	var duration_ms := 0
	for row: Dictionary in plan.frames:
		var texture_index: int = int(row.get("image_index", -1))
		if row.get("frame") != frames.size() or texture_index < 0 or texture_index >= textures.size() \
				or row.get("duration_ms") not in [33.0, 3000.0] or row.get("offset_xy", []).size() != 2:
			return false
		frames.append(row.duplicate(true))
		duration_ms += int(row.duration_ms)
	if duration_ms != 4980:
		return false
	_textures = textures
	_records = frames
	_ready_to_start = true
	return true


func start_sprite_track() -> bool:
	if not _ready_to_start or _current != -1 or not is_visible_in_tree():
		return false
	_set_frame(0)
	set_process(true)
	return true


func _process(delta: float) -> void:
	_remaining_ms -= delta * 1000.0
	if _remaining_ms > 0:
		return
	if _current + 1 < _records.size():
		_set_frame(_current + 1)
		return
	set_process(false)
	_sprite.hide()
	sprite_track_finished.emit()


func _set_frame(index: int) -> void:
	var frame: Dictionary = _records[index]
	var asset_index: int = int(frame.image_index)
	_sprite.texture = _textures[asset_index]
	_sprite.position = Vector2(frame.offset_xy[0], frame.offset_xy[1])
	_sprite.size = _sprite.texture.get_size()
	_sprite.show()
	_current = index
	_remaining_ms += frame.duration_ms
	sprite_frame_presented.emit(index, asset_index, _sprite.get_rect())
