extends RefCounted
## Shared visual construction for the storage and settings pages.

const SystemButton = preload("res://system/system_button.gd")
const SystemSlider = preload("res://system/system_slider.gd")

const INK := Color("#1e2d46")
const RED := Color("#a43a2d")
const PAPER := Color("#fffaf0")
const HOVER_TINT := Color(1.0, 0.96, 0.88)
const HELD_TINT := Color(0.82, 0.76, 0.72)
const DISABLED_TINT := Color(0.71, 0.70, 0.67, 0.54)


const H = preload("res://formal/ui/h12.gd")
const AVATAR = preload("res://system/avatar.gdshader")
const PORTRAITS := {
	"渡来明日香":"asuka","明日香":"asuka","山科京":"kyo","京":"kyo","玉泉日和子":"hiyoko","日和子":"hiyoko",
	"凤鸣":"naru","鸣":"naru","鳳鳴":"naru","鳴":"naru","香田亚衣":"ai","亚衣":"ai","香田亜衣":"ai","亜衣":"ai",
	"羽田小鸠":"kobato","小鸠":"kobato","羽田小鳩":"kobato","小鳩":"kobato","林田美咲":"misaki","美咲":"misaki"
}
static var _portrait_material: ShaderMaterial
static var _thumbs := {}


static func make_button(caption: String, variant: String = "secondary") -> Button:
	var button := SystemButton.new()
	button.text = caption
	button.mouse_force_pass_scroll_events = true
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	button.keep_pressed_outside = false
	var kind: String = {"primary":"red","back":"flat","tab":"tab","card":"soft","check":"tab"}.get(variant, "normal")
	H.button(button, kind, 21)
	button.normal_skin = button.get_theme_stylebox("normal")
	button.held_skin = H.box(Color("#edd9bb"), H.RED, 2)
	button.selected_skin = button.get_theme_stylebox("pressed")
	if variant == "card":
		button.normal_skin = H.box(Color("#fffdf6"), H.RULE, 1, 2, 2)
		button.selected_skin = H.box(Color("#fff4de"), H.RED, 2, 2, 3)
		for state: String in ["hover", "hover_pressed"]:
			button.add_theme_stylebox_override(state, button.selected_skin)
		button._show_rest()
	if variant == "check":
		segment(button)
	elif variant == "tab":
		ink_tab(button)
	return button


static func card_box(selected: bool = false) -> StyleBoxFlat:
	return H.box(Color("#fff5e0") if selected else H.PAPER, H.RED if selected else H.RULE, 1, 3)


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


static func avatar(parent: Control, speaker: String, bounds: Rect2) -> TextureRect:
	var key: String = PORTRAITS.get(speaker,"")
	if key.is_empty():
		var narration := speaker.is_empty() or speaker == "旁白"
		var icon := H.pic(parent,H.icon("quill" if narration else "pen",64),Rect2(bounds.get_center()-Vector2(16,16),Vector2(32,32)),Color("#687d87") if narration else Color("#3a5979"))
		icon.name = "Quill" if narration else "Pen"
		return icon
	if _portrait_material == null:
		_portrait_material = ShaderMaterial.new()
		_portrait_material.shader = AVATAR
	var image := H.pic(parent,load("res://flowchart/art/routes/%s.png" % key),bounds)
	image.material = _portrait_material
	image.name = "Avatar"
	return image


static func _skin(b: Button, normal: StyleBox, over: StyleBox, selected: StyleBox, ink: Color, active: Color) -> void:
	b.add_theme_stylebox_override("normal",normal)
	b.add_theme_stylebox_override("disabled",normal)
	b.add_theme_stylebox_override("hover",over)
	b.add_theme_stylebox_override("pressed",selected)
	b.add_theme_stylebox_override("hover_pressed",selected)
	for state in ["normal","focus","hover","pressed","hover_pressed","disabled"]:
		var c := active if state in ["pressed","hover_pressed"] else H.RED if state == "hover" else Color(ink,0.38) if state == "disabled" else ink
		b.add_theme_color_override("font%s_color" % ("" if state == "normal" else "_"+state),c)
		b.add_theme_color_override("icon_"+state+"_color",c)
	if b is SystemButton:
		b.normal_skin = normal
		b.selected_skin = selected
		b.held_skin = selected


static func ink_tab(b: Button) -> void:
	var clear := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0)
	var underline := H.box(Color.TRANSPARENT,H.RED,0,0)
	underline.border_width_bottom = 3
	underline.expand_margin_left = -14
	underline.expand_margin_right = -14
	_skin(b,clear,clear,underline,H.INK,H.RED)


static func nav(b: Button) -> void:
	var clear := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0)
	var hover := H.box(Color("#fff5df"),H.RULE,0)
	var selected := H.box(Color("#284967"),H.RED,0,1,4)
	selected.border_width_left = 5
	var focus := H.box(Color.TRANSPARENT,Color("#688aa4"),1,2)
	focus.draw_center = false
	focus.set_expand_margin_all(2)
	b.add_theme_stylebox_override("focus",focus)
	for skin in [clear,hover,selected]:
		skin.content_margin_left = 19
	_skin(b,clear,hover,selected,H.INK,Color.WHITE)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.add_theme_constant_override("h_separation",14)


static func segment(b: Button) -> void:
	var normal := H.box(Color("#fffdf5"),Color("#a0b0bd99"),1,1)
	var selected := H.box(Color("#2d526e"),Color("#2d526e"),1,1)
	_skin(b,normal,H.box(Color("#fff7eb"),H.RULE,1,1),selected,H.INK,Color.WHITE)


static func _thumb(color: String) -> Texture2D:
	if not _thumbs.has(color):
		_thumbs[color] = H.svg('<path fill="#fff7e5" stroke="#ac3943" d="M13 1 25 13 13 25 1 13Z"/><path fill="#%s" d="M13 3.4 22.6 13 13 22.6 3.4 13Z"/>' % color,26,26,"0 0 26 26")
	return _thumbs[color]


static func _rail(color: String) -> StyleBoxFlat:
	var rail := H.box(Color(color),Color.TRANSPARENT,0,2)
	rail.content_margin_top = 3
	rail.content_margin_bottom = 3
	return rail


static func style_slider(slider: HSlider) -> void:
	var fill := _rail("436c89")
	var hover := _rail("345d7f")
	var focus := H.box(Color.TRANSPARENT,H.MUTED,1)
	focus.draw_center = false
	if slider is SystemSlider:
		slider.rest_thumb = _thumb("ab3e4a")
		slider.hover_thumb = _thumb("ce525b")
		slider.held_thumb = _thumb("842936")
		slider.rest_fill = fill
		slider.hover_fill = hover
		slider.held_fill = _rail("294d67")
	slider.add_theme_icon_override("grabber",_thumb("ab3e4a"))
	slider.add_theme_icon_override("grabber_highlight",_thumb("ce525b"))
	slider.add_theme_icon_override("grabber_disabled",_thumb("a9b6bb"))
	slider.add_theme_stylebox_override("slider",_rail("c9d5d4"))
	slider.add_theme_stylebox_override("grabber_area",fill)
	slider.add_theme_stylebox_override("grabber_area_highlight",hover)
	slider.add_theme_stylebox_override("focus",focus)


static func make_slider() -> HSlider:
	var slider := SystemSlider.new()
	slider.scrollable = false
	slider.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	slider.mouse_force_pass_scroll_events = true
	style_slider(slider)
	return slider


static func style_list(button: Button, pixels := 20) -> void:
	H.button(button,"normal",pixels)
	if button is OptionButton:
		button.add_theme_icon_override("arrow",H.icon("down",18))
		button.add_theme_constant_override("modulate_arrow",1)
		button.add_theme_constant_override("arrow_margin",8)
	_popup(button.get_popup(),pixels)


static func _popup(menu: PopupMenu,pixels: int) -> void:
	for child in menu.get_children():
		if child is PopupMenu:
			_popup(child,pixels)
	menu.add_theme_font_override("font",H.hui())
	menu.add_theme_font_size_override("font_size",pixels)
	var paper := H.box(H.PAPER,Color("#9eb0b6"),1,3)
	paper.set_content_margin_all(9)
	menu.add_theme_stylebox_override("panel",paper)
	menu.add_theme_stylebox_override("hover",H.box(Color("#2d526e"),H.RULE,0,2))
	menu.add_theme_color_override("font_color",H.INK)
	menu.add_theme_color_override("font_hover_color",Color.WHITE)
	menu.add_theme_color_override("font_disabled_color",Color(H.MUTED,0.55))
	menu.add_theme_constant_override("v_separation",12)
	menu.add_theme_constant_override("item_start_padding",8)
	menu.add_theme_constant_override("item_end_padding",8)


static func toggle(check: CheckButton) -> void:
	_skin(check,H.box(Color.TRANSPARENT,H.RULE,0),H.box(Color("#fff5df"),H.RULE,0),H.box(Color("#eef3f3"),H.RULE,0),H.INK,H.INK)
	for side in ["checked","unchecked"]:
		var active: bool = side == "checked"
		var shape := '<rect x="1" y="1" width="54" height="24" rx="12" fill="#%s"/><circle cx="%d" cy="13" r="9" fill="#fffdf5"/>' % ["2d526e" if active else "97aab2",43 if active else 13]
		var image := H.svg(shape,56,26,"0 0 56 26")
		check.add_theme_icon_override(side,image)
		check.add_theme_icon_override(side+"_disabled",image)


static func rule(parent: Control, a: Vector2, b: Vector2, color := H.RULE) -> void:
	var line := Control.new()
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(line)
	line.draw.connect(func() -> void: line.draw_dashed_line(a,b,color,1,3))


static func paper_card(card: Panel) -> void:
	card.add_theme_stylebox_override("panel",H.box(H.PAPER,H.RULE,1,1,16))
	var stock := ColorRect.new()
	card.add_child(stock)
	card.move_child(stock,0)
	stock.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	H.sheet(stock,2,H.PAPER,8,19,45)

