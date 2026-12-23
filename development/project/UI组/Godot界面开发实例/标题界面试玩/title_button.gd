extends Control

signal activated

const BACKING = preload("res://title_backing.gdshader")
const INK_FILTER = preload("res://title_ink.gdshader")
const GLYPH_SCALE := 4.0
const FONT_RASTER_SIZE := int(36 * GLYPH_SCALE)
const INK_SIZE := Vector2(244.0, 56.0)
const REST := 0.0
const HOVER := 1.0
const DOWN := 2.0

var caption: String
var font: FontVariation

var _ink: TextureRect
var _backing: ShaderMaterial
var _hovering := false
var _armed := false


func _ready() -> void:
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	mouse_entered.connect(_enter)
	mouse_exited.connect(_leave)
	get_window().focus_exited.connect(_leave)

	_backing = ShaderMaterial.new()
	_backing.shader = BACKING
	var strip := ColorRect.new()
	strip.name = "Backing"
	strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	strip.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	strip.material = _backing
	add_child(strip)

	# Four source pixels per logical pixel keep the 1.25 px outline and
	# provide enough coverage samples to soften the edges of the brushwork.
	var glyph_view := SubViewport.new()
	glyph_view.size = Vector2i(INK_SIZE * GLYPH_SCALE)
	glyph_view.transparent_bg = true
	glyph_view.disable_3d = true
	glyph_view.render_target_update_mode = SubViewport.UPDATE_ONCE
	add_child(glyph_view)

	var label := Label.new()
	label.size = Vector2(glyph_view.size)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.text = caption
	label.add_theme_font_override("font", font)
	label.add_theme_font_size_override("font_size", FONT_RASTER_SIZE)
	label.add_theme_color_override("font_color", Color.WHITE)
	label.add_theme_color_override("font_outline_color", Color.BLACK)
	label.add_theme_constant_override("outline_size", 5)
	glyph_view.add_child(label)

	var ink_material := ShaderMaterial.new()
	ink_material.shader = INK_FILTER
	_ink = TextureRect.new()
	_ink.name = "Caption"
	_ink.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ink.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_ink.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_ink.texture = glyph_view.get_texture()
	_ink.material = ink_material
	_ink.position.x = (size.x - INK_SIZE.x) * 0.5
	_ink.size = INK_SIZE
	add_child(_ink)
	_refresh()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if Rect2(Vector2.ZERO, size).has_point(event.position):
			_enter()
		else:
			_leave()
		return

	if event is not InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT:
		return

	_hovering = Rect2(Vector2.ZERO, size).has_point(event.position)
	var accepted_click: bool = not event.pressed and _armed and _hovering
	_armed = event.pressed and _hovering
	_refresh()
	accept_event()
	if accepted_click:
		activated.emit()


func _enter() -> void:
	_hovering = true
	_refresh()


func _leave() -> void:
	_hovering = false
	_armed = false
	_refresh()


func _refresh() -> void:
	var state := DOWN if _armed else (HOVER if _hovering else REST)
	_backing.set_shader_parameter("interaction", state)
	_ink.position.y = -2.0 if _armed else -3.0
