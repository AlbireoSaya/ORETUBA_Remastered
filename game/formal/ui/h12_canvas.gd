extends CanvasLayer
## Keep the common UI in its design frame. The window owns letterboxing
## outside the chosen aspect. The stage and films already own the full frame.
# Prime this shared shader before the title can request Prelude on a
# worker. Its first load owns renderer resources until the last page exits.
const SideShader := preload("res://formal/ui/h12_sides.gdshader")
const Frame := preload("res://formal/hd_frame.gd")
const DESIGN := Frame.DESIGN

static func install(root: Control) -> void:
	root.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	root.position = Vector2.ZERO
	root.size = DESIGN
	var window := root.get_window()
	if window == null or window.has_node("H12Canvas") or window.has_meta("h12_installing"):
		return
	var canvas := new()
	canvas.name = "H12Canvas"
	window.set_meta("h12_installing", true)
	window.add_child.call_deferred(canvas)


func _ready() -> void:
	get_window().remove_meta("h12_installing")
	layer = 119
	Frame.watch(self, _layout)


func _layout() -> void:
	# Legacy capture widgets use this layer as their 4:3 framing flag.
	visible = not Frame.is_wide(self)
