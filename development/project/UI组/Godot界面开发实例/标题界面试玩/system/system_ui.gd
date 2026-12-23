extends RefCounted
## Shared visual construction for the storage and settings pages.

const SystemButton = preload("res://system/system_button.gd")
const SystemSlider = preload("res://system/system_slider.gd")

const CARD = preload("res://system/assets/modules/card_normal.png")
const CARD_SELECTED = preload("res://system/assets/modules/card_selected.png")
const INDIGO = preload("res://system/assets/modules/button_indigo.png")
const VERMILION = preload("res://system/assets/modules/button_vermilion.png")
const SELECTION_MARK = preload("res://system/assets/modules/selection_mark.png")
const SLIDER_THUMB = preload("res://system/assets/modules/slider_knob.png")
const SLIDER_THUMB_HOVER = preload("res://system/assets/modules/slider_knob_hover.png")
const SLIDER_THUMB_HELD = preload("res://system/assets/modules/slider_knob_down.png")
const SLIDER_THUMB_DISABLED = preload("res://system/assets/modules/slider_knob_disabled.png")
const SLIDER_TRACK = preload("res://system/assets/modules/slider_track.png")
const SLIDER_FILL = preload("res://system/assets/modules/slider_fill.png")

const INK := Color("#1e2d46")
const RED := Color("#a43a2d")
const PAPER := Color("#fffaf0")
const HOVER_TINT := Color(1.0, 0.96, 0.88)
const HELD_TINT := Color(0.82, 0.76, 0.72)
const DISABLED_TINT := Color(0.71, 0.70, 0.67, 0.54)


static func make_button(caption: String, variant: String = "secondary") -> Button:
	var button := SystemButton.new()
	button.text = caption
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	button.keep_pressed_outside = false
	button.mouse_force_pass_scroll_events = true
	button.add_theme_stylebox_override("focus", _focus_box())
	button.add_theme_font_size_override("font_size", 19)
	var regular: StyleBox
	var hover: StyleBox
	var selected: StyleBox
	var selected_hover: StyleBox
	var held: StyleBox
	var disabled: StyleBox
	var text_color := INK
	match variant:
		"card", "tab", "check", "back":
			regular = StyleBoxEmpty.new() if variant == "back" else card_box(false)
			hover = _tinted(card_box(false), HOVER_TINT)
			selected = card_box(true)
			selected_hover = _tinted(card_box(true), HOVER_TINT)
			held = _tinted(card_box(true), HELD_TINT)
			disabled = _tinted(card_box(false), DISABLED_TINT)
		_:
			var art: Texture2D = VERMILION if variant == "primary" else INDIGO
			var face := _box(art, Vector4i(5, 15, 15, 5), Vector4i(13, 7, 13, 7))
			regular = face
			hover = _tinted(face, Color(1.22, 1.17, 1.12))
			selected = _tinted(face, HELD_TINT)
			selected_hover = _tinted(face, Color(1.06, 1.04, 1.02))
			held = _tinted(face, Color(0.69, 0.69, 0.69))
			disabled = _tinted(face, Color(0.75, 0.75, 0.75, 0.19))
			text_color = PAPER
	if variant == "tab":
		button.selection_mark = SELECTION_MARK
		selected = _tinted(card_box(false), Color(1.0, 0.93, 0.86))
		selected_hover = _tinted(card_box(false), Color(1.0, 0.86, 0.74))
		held = _tinted(card_box(false), HELD_TINT)
	button.normal_skin = regular
	button.selected_skin = selected
	button.held_skin = held
	button.add_theme_stylebox_override("normal", regular)
	button.add_theme_stylebox_override("hover", hover)
	button.add_theme_stylebox_override("pressed", selected)
	button.add_theme_stylebox_override("hover_pressed", selected_hover)
	button.add_theme_stylebox_override("disabled", disabled)
	for state: String in ["font_color", "font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		button.add_theme_color_override(state, text_color)
	button.add_theme_color_override("font_disabled_color", Color("#515762"))
	return button


static func card_box(selected: bool = false) -> StyleBoxTexture:
	var texture: Texture2D = CARD_SELECTED if selected else CARD
	var left := 23 if selected else 13
	return _box(texture, Vector4i(left, 8, 13, 11), Vector4i(10, 5, 10, 5))


static func make_slider() -> HSlider:
	var slider := SystemSlider.new()
	slider.scrollable = false
	slider.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	slider.mouse_force_pass_scroll_events = true
	slider.rest_thumb = SLIDER_THUMB
	slider.hover_thumb = SLIDER_THUMB_HOVER
	slider.held_thumb = SLIDER_THUMB_HELD
	var margins := Vector4i(2, 2, 2, 2)
	var padding := Vector4i(0, 3, 0, 3)
	var fill := _box(SLIDER_FILL, margins, padding)
	slider.rest_fill = fill
	slider.hover_fill = _tinted(fill, Color(1.16, 1.07, 1.0))
	slider.held_fill = _tinted(fill, HELD_TINT)
	slider.add_theme_icon_override("grabber", SLIDER_THUMB)
	slider.add_theme_icon_override("grabber_highlight", SLIDER_THUMB_HOVER)
	slider.add_theme_icon_override("grabber_disabled", SLIDER_THUMB_DISABLED)
	slider.add_theme_stylebox_override("slider", _box(SLIDER_TRACK, margins, padding))
	slider.add_theme_stylebox_override("grabber_area", slider.rest_fill)
	slider.add_theme_stylebox_override("grabber_area_highlight", slider.hover_fill)
	return slider


static func wire_feedback(control: Control, hover_callback: Callable, down_callback: Callable) -> void:
	if control is BaseButton:
		var button := control as BaseButton
		button.mouse_entered.connect(func() -> void:
			if not button.disabled and hover_callback.is_valid():
				hover_callback.call()
		)
		button.button_down.connect(down_callback)
	elif control is HSlider:
		var slider := control as HSlider
		slider.mouse_entered.connect(func() -> void:
			if slider.editable and hover_callback.is_valid():
				hover_callback.call()
		)
		slider.drag_started.connect(down_callback)


static func _box(texture: Texture2D, slice: Vector4i, pad: Vector4i) -> StyleBoxTexture:
	var box := StyleBoxTexture.new()
	box.texture = texture
	for side in [SIDE_LEFT, SIDE_TOP, SIDE_RIGHT, SIDE_BOTTOM]:
		box.set_texture_margin(side, slice[side])
		box.set_content_margin(side, pad[side])
	return box


static func _tinted(box: StyleBoxTexture, tint: Color) -> StyleBoxTexture:
	var tinted := box.duplicate() as StyleBoxTexture
	tinted.modulate_color = tint
	return tinted


static func _focus_box() -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.draw_center = false
	box.border_color = RED
	box.set_border_width_all(1)
	box.expand_margin_left = 2
	box.expand_margin_top = 2
	box.expand_margin_right = 2
	box.expand_margin_bottom = 2
	return box
