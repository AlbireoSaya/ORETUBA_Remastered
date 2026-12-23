extends RefCounted

# Values in the 1440 x 1080 Artwork plane. The original title keeps its own
# untouched layout. Move the actual focus targets, never a second button tree.
const RIGHT := ["asu21", "miy01", "miy05", "hiy10a", "ai_38", "kob28a", "kob27", "mis76"]
const HANDS := ["hiy09", "mis74a"]
const GROUP := "tl2_bg1"
const SHIFT := 960.0
const LOW_Y := 527.0
const LOW_SCALE := 0.90
const GROUP_LOGO := 0.66
const PARTS := ["Menu", "Products", "StartRing", "ContinueRing", "Art/Brand", "Art/Quest", "Mist"]
const MIST_MASK := """
shader_type canvas_item;
render_mode unshaded;
uniform bool upper = false;
uniform float clear_at = 0.4;
void fragment() {
	float w = smoothstep(clear_at - 0.060, clear_at + 0.060, UV.y);
	COLOR.a *= upper ? 1.0 - w : w;
}
"""
var _art: Control
var _backdrop: TextureRect
var _base: TextureRect
var _mist: TextureRect
var _cap: TextureRect
var _original := {}
var _backdrop_color := Color.WHITE
var _base_visible := true
var _mist_flip := false
var _mist_material: Material


func attach(panel: Control) -> bool:
	_art = panel.get_node_or_null("Artwork") as Control
	_backdrop = panel.get_node_or_null("Backdrop") as TextureRect
	if _art == null or _backdrop == null or not _art.has_method("has_pressed_button"):
		return false
	_base = _art.get_node_or_null("TwinCity") as TextureRect
	_mist = _art.get_node_or_null("Mist") as TextureRect
	if _base == null or _mist == null:
		return false
	for path: String in PARTS:
		var part := _art.get_node_or_null(path) as Control
		if part == null:
			return false
		_original[path] = [part.position, part.scale]
	_backdrop_color = _backdrop.self_modulate
	_base_visible = _base.visible
	_mist_flip = _mist.flip_h
	_mist_material = _mist.material
	return true


func pressed() -> bool:
	return is_instance_valid(_art) and _art.is_visible_in_tree() and (
		bool(_art.call("has_pressed_button")) or Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT))


func show_base() -> void:
	if is_instance_valid(_base):
		_base.visible = _base_visible
	if is_instance_valid(_backdrop):
		_backdrop.self_modulate = _backdrop_color


func restore() -> void:
	show_base()
	if is_instance_valid(_cap):
		_cap.hide()
		_cap.queue_free()
		_cap = null
	if not is_instance_valid(_art) or not is_instance_valid(_mist):
		return
	_mist.flip_h = _mist_flip
	_mist.material = _mist_material
	for path: String in _original:
		var part := _art.get_node_or_null(path) as Control
		if part != null:
			part.position = _original[path][0]
			part.scale = _original[path][1]
	_align()


func _align() -> void:
	if _art.is_inside_tree() and _art.has_method("_align_art"):
		_art.call("_align_art")


func _place(path: String, offset: Vector2, factor: float) -> void:
	var part := _art.get_node(path) as Control
	var origin: Vector2 = _original[path][0]
	var start: Vector2 = _original[path][1]
	part.position = origin * factor + offset
	part.scale = start * factor


func apply(id: String) -> void:
	# The two hands scenes need a clear lower right. In the ensemble the
	# left woman's eyes are at y=299..319, below the smaller pair of marks.
	var ensemble := id == GROUP
	var split := ensemble or id in HANDS
	var menu_right := ensemble or id in RIGHT
	var brand_right := id in RIGHT or id in HANDS
	var k := LOW_SCALE if split else 1.0
	var move := Vector2(SHIFT if menu_right else 0.0, LOW_Y - 385.0 * k if split else 0.0)
	for path: String in ["Menu", "StartRing", "ContinueRing"]:
		_place(path, move, k)
	for path: String in ["Products", "Art/Brand", "Art/Quest"]:
		_place(path, Vector2(SHIFT if brand_right else 0.0, 0.0), GROUP_LOGO if ensemble else 1.0)
	_mist.position.x = 1440.0 - _mist.size.x if menu_right else 0.0
	_mist.flip_h = menu_right
	if split:
		_split_mist(brand_right, ensemble)
	_base.hide()
	# Keep the formal H / product picker state machine and its Shade intact.
	# Only the original texture stops drawing while the new page is present.
	_backdrop.self_modulate.a = 0.0
	_align()


func _split_mist(brand_right: bool, ensemble: bool) -> void:
	# Reuse the existing mist texture on both edges, clear between the two
	# bands so that the foreground eyes do not sit behind the white veil.
	var shader := Shader.new()
	shader.code = MIST_MASK
	var bottom := ShaderMaterial.new()
	bottom.shader = shader
	bottom.set_shader_parameter(&"clear_at", 0.47)
	_mist.material = bottom
	var top := ShaderMaterial.new()
	top.shader = shader
	top.set_shader_parameter(&"upper", true)
	top.set_shader_parameter(&"clear_at", 0.205 if ensemble else 0.34)
	_cap = TextureRect.new()
	_cap.name = "TitleMistCap"
	_cap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cap.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_cap.texture = _mist.texture
	_cap.material = top
	_cap.size = _mist.size
	_cap.position.x = 1440.0 - _mist.size.x if brand_right else 0.0
	_cap.flip_h = brand_right
	_art.add_child(_cap)
	_art.move_child(_cap, _mist.get_index() + 1)
