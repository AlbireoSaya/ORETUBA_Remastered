extends RefCounted
## Shared visual construction for the storage and settings pages.

const SystemButton = preload("res://system/system_button.gd")
const SystemSlider = preload("res://system/system_slider.gd")

const INK := Color("#143b5c")
const RED := Color("#137db1")
const PAPER := Color("#f6fbff")
const HOVER_TINT := Color(1.0, 0.96, 0.88)
const HELD_TINT := Color(0.82, 0.76, 0.72)
const DISABLED_TINT := Color(0.71, 0.70, 0.67, 0.54)


const H = preload("res://formal/ui/h12.gd")
const PORTRAITS := {
	"渡来明日香":"asuka","明日香":"asuka","山科京":"kyo","京":"kyo","玉泉日和子":"hiyoko","日和子":"hiyoko",
	"凤鸣":"naru","鸣":"naru","鳳鳴":"naru","鳴":"naru","香田亚衣":"ai","亚衣":"ai","香田亜衣":"ai","亜衣":"ai",
	"羽田小鸠":"kobato","小鸠":"kobato","羽田小鳩":"kobato","小鳩":"kobato","林田美咲":"misaki","美咲":"misaki"
}
static var _thumbs := {}


static func make_button(caption: String, variant: String = "secondary", parent: Control = null) -> Button:
	var button := SystemButton.new()
	button.mouse_force_pass_scroll_events = true
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	button.keep_pressed_outside = false
	var kind: String = {"primary":"red","back":"flat","tab":"tab","card":"soft","check":"tab"}.get(variant, "normal")
	if caption == "取消": kind = "cancel"
	H.button(button, kind, 21)
	button.normal_skin = button.get_theme_stylebox("normal")
	button.held_skin = button.normal_skin if kind=="cancel" else H.box(Color("#c3e9ff"), H.RED, 2)
	button.selected_skin = button.get_theme_stylebox("pressed")
	if variant == "card":
		button.normal_skin = H.box(Color("#ffffffb0"), H.RULE, 1, 2, 2)
		button.selected_skin = H.box(Color("#e9f8ff"), H.RED, 2, 2, 3)
		for state: String in ["hover", "hover_pressed"]:
			button.add_theme_stylebox_override(state, button.selected_skin)
		button._show_rest()
	if variant == "check":
		segment(button)
	elif variant == "tab":
		ink_tab(button)
	# A nonempty caption forces text shaping. Attach the styled button
	# first so it already inherits its final font when shaping starts.
	if parent != null:
		parent.add_child(button)
	button.text = caption
	return button


static func card_box(selected: bool = false) -> StyleBoxFlat:
	return H.box(Color("#ecf8ff") if selected else H.PAPER, H.RED if selected else H.RULE, 1, 3)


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
	var image := H.pic(parent,H.sticker(key),bounds)
	image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	image.name = "Avatar"
	return image


static func _skin(b: Button, normal: StyleBox, over: StyleBox, selected: StyleBox, ink: Color, active: Color) -> void:
	b.begin_bulk_theme_override()
	b.add_theme_stylebox_override("normal",normal)
	b.add_theme_stylebox_override("disabled",normal)
	b.add_theme_stylebox_override("hover",over)
	b.add_theme_stylebox_override("pressed",selected)
	b.add_theme_stylebox_override("hover_pressed",selected)
	for state in ["normal","focus","hover","pressed","hover_pressed","disabled"]:
		var c := active if state in ["pressed","hover_pressed"] else H.RED if state == "hover" else Color(ink,0.38) if state == "disabled" else ink
		b.add_theme_color_override("font%s_color" % ("" if state == "normal" else "_"+state),c)
		b.add_theme_color_override("icon_"+state+"_color",c)
	b.end_bulk_theme_override()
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
	var hover := H.box(Color("#e5f6ff"),H.RULE,0)
	var selected := H.box(Color("#c9ebffda"),H.RED,0,1)
	selected.border_width_left = 5
	var focus := H.box(Color.TRANSPARENT,Color("#4786a6"),1,2)
	focus.draw_center = false
	focus.set_expand_margin_all(2)
	b.add_theme_stylebox_override("focus",focus)
	for skin in [clear,hover,selected]:
		skin.content_margin_left = 19
	_skin(b,clear,hover,selected,H.INK,H.RED)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.add_theme_constant_override("h_separation",14)


static func segment(b: Button) -> void:
	var normal := H.box(Color("#e9f2f8"),Color("#aec9d977"),1,1)
	var selected := H.box(Color("#107db4"),Color("#107db4"),1,1)
	_skin(b,normal,H.box(Color("#d7eeff"),H.RULE,1,1),selected,H.INK,Color.WHITE)


static func _thumb(color: String) -> Texture2D:
	if not _thumbs.has(color):
		_thumbs[color] = H.svg('<circle cx="13" cy="13" r="12" fill="white" stroke="#bfd2df"/><circle cx="13" cy="13" r="7" fill="#%s"/>' % color,23,23,"0 0 26 26")
	return _thumbs[color]


static func _rail(color: String) -> StyleBoxFlat:
	var rail := H.box(Color(color),Color.TRANSPARENT,0,2)
	rail.content_margin_top = 3
	rail.content_margin_bottom = 3
	return rail


static func style_slider(slider: HSlider) -> void:
	var fill := _rail("1475a4")
	var hover := _rail("1475a4")
	var focus := H.box(Color.TRANSPARENT,H.MUTED,1)
	focus.draw_center = false
	if slider is SystemSlider:
		slider.rest_thumb = _thumb("1475a4")
		slider.hover_thumb = _thumb("1a9adf")
		slider.held_thumb = _thumb("155581")
		slider.rest_fill = fill
		slider.hover_fill = hover
		slider.held_fill = _rail("294d67")
	slider.begin_bulk_theme_override()
	slider.add_theme_icon_override("grabber",_thumb("1475a4"))
	slider.add_theme_icon_override("grabber_highlight",_thumb("1a9adf"))
	slider.add_theme_icon_override("grabber_disabled",_thumb("a9b6bb"))
	slider.add_theme_stylebox_override("slider",_rail("cfdee6"))
	slider.add_theme_stylebox_override("grabber_area",fill)
	slider.add_theme_stylebox_override("grabber_area_highlight",hover)
	slider.add_theme_stylebox_override("focus",focus)
	slider.end_bulk_theme_override()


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


static func toggle(check: CheckButton) -> void:
	_skin(check,H.box(Color.TRANSPARENT,H.RULE,0),H.box(Color("#e5f6ff"),H.RULE,0),H.box(Color("#e2f3ff"),H.RULE,0),H.INK,H.INK)
	for side in ["checked","unchecked"]:
		var active: bool = side == "checked"
		var shape := '<rect x="1" y="1" width="54" height="24" rx="12" fill="#%s"/><circle cx="%d" cy="13" r="9" fill="#e9f2f8"/>' % ["107db4" if active else "92aabe",43 if active else 13]
		var image := H.svg(shape,56,26,"0 0 56 26")
		check.add_theme_icon_override(side,image)
		check.add_theme_icon_override(side+"_disabled",image)


static func rule(parent: Control, a: Vector2, b: Vector2, color := H.RULE) -> void:
	var line := Control.new()
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(line)
	line.draw.connect(func() -> void: line.draw_dashed_line(a,b,color,1,3))


static func paper_card(card: Panel) -> void:
	card.add_theme_stylebox_override("panel",H.box(H.PAPER,H.RULE,1,9,16))
	var stock := ColorRect.new()
	card.add_child(stock)
	card.move_child(stock,0)
	stock.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stock.mouse_filter = Control.MOUSE_FILTER_IGNORE
	H.sheet(stock,2,H.PAPER,0,0,0)


static var _switches := {}
static func switch_icon(enabled: bool) -> Texture2D:
	if not _switches.has(enabled):
		var data := '<rect x="1" y="1" rx="12" width="48" height="24" stroke="#91afc5" fill="#%s"/><circle cx="%d" cy="13" r="9" fill="#%s"/>'%["0e7eb5" if enabled else "f9fcff",37 if enabled else 13,"ffffff" if enabled else "6e8b9e"]
		_switches[enabled] = H.svg(data,46,24,"0 0 50 26")
	return _switches[enabled]
