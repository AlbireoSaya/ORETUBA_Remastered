extends RefCounted
## The window renders the output raster. Script coordinates, text metrics,
## save geometry and GUI hit boxes remain in the authored 1280 x 960 space.
## A single transform applies to *all* CanvasLayers, including the title
## before the handoff to Player. Never derive a new layout from a saved rect.
const DESIGN := Vector2(1280, 960)
const OUTPUT := Vector2i(1920, 1080)
const CLASSIC := Vector2i(1440, 1080)
const DENSITY := 9.0 / 8.0
const WIDE := "宽屏 16:9"
const ORIGINAL := "原画 4:3"
const KEY := &"wingless_hd_layout"
const FILL := &"wingless_hd_fill"
const WING := 240.0 / DENSITY
const BOUNDS := Rect2(-WING, 0.0, DESIGN.x + 2.0 * WING, DESIGN.y)
signal changed
var wide := false


static func _state(window: Window):
	if not window.has_meta(KEY):
		window.set_meta(KEY, new())
	return window.get_meta(KEY)


static func is_wide(node: Node) -> bool:
	if not node.is_inside_tree():
		return false
	var window := node.get_window()
	return window != null and window.has_meta(KEY) and _state(window).wide


static func bounds(node: Node) -> Rect2:
	return BOUNDS if is_wide(node) else Rect2(Vector2.ZERO, DESIGN)


static func configure(window: Window, selection: String) -> void:
	var state = _state(window)
	var capture := Engine.has_meta(&"wingless_movie_recording") or not Engine.get_write_movie_path().is_empty()
	var wide_now := not capture and selection != ORIGINAL
	var raster := OUTPUT if wide_now else CLASSIC
	var scale_factor := DENSITY
	if capture:
		raster = Vector2i(DESIGN)
		scale_factor = 1.0
	var offset := Vector2(240, 0) if wide_now else Vector2.ZERO
	var different: bool = state.wide != wide_now
	state.wide = wide_now
	# -213 1/3 design units is exactly -240 output pixels. Rounding that
	# before projection shifts the picture and blurs a 1:1 texture.
	window.gui_snap_controls_to_pixels = not wide_now
	window.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	window.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	window.content_scale_size = raster
	window.global_canvas_transform = Transform2D(0.0, Vector2.ONE * scale_factor, 0.0, offset)
	if different:
		state.changed.emit()


static func watch(node: Node, update: Callable) -> void:
	# Sheets can be created off-tree, moved or discarded during the title
	# handoff. Static Callables bound to a freed Control are still callable.
	# Limit the lifetime of every subscription to its visit in this window.
	if not node.tree_entered.is_connected(_attach.bind(node, update)):
		node.tree_entered.connect(_attach.bind(node, update))
	if node.is_inside_tree():
		_attach(node, update)


static func _attach(node: Node, update: Callable) -> void:
	var state = _state(node.get_window())
	if not state.changed.is_connected(update):
		state.changed.connect(update)
		node.tree_exiting.connect(_detach.bind(state.changed, update), CONNECT_ONE_SHOT)
	update.call()


static func _detach(changed_signal: Signal, update: Callable) -> void:
	if changed_signal.is_connected(update):
		changed_signal.disconnect(update)


static func fill(item: Control) -> void:
	# Godot compares bound Callables without comparing their bound arguments.
	# A distinct closure per item keeps the stage, sidebar, gallery and all
	# paper backgrounds subscribed simultaneously.
	if not item.has_meta(FILL):
		item.set_meta(FILL, func() -> void: _place(item))
	watch(item, item.get_meta(FILL))


static func _place(item: Control) -> void:
	var box := bounds(item)
	item.set_anchors_preset(Control.PRESET_TOP_LEFT)
	item.position = box.position
	item.size = box.size


static func density(item: CanvasItem) -> Vector2:
	# CanvasItem.get_screen_transform() can include desktop/DPI offsets.
	# Use the actual output transform, including the global safe-area scale.
	var viewport := item.get_viewport()
	if viewport == null:
		return Vector2.ONE
	return (viewport.get_final_transform() * item.get_global_transform_with_canvas()).get_scale().abs()
