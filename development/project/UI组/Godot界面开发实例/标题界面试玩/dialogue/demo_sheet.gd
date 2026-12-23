extends Control

signal closed
signal volume_changed(scale: float)

var _title: Label
var _body: Label
var _volume: HSlider


func _ready() -> void:
	var dim := ColorRect.new()
	dim.color = Color(0.025, 0.04, 0.06, 0.50)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)

	var panel := PanelContainer.new()
	var frame := StyleBoxFlat.new()
	frame.bg_color = Color(0.08, 0.11, 0.15, 0.98)
	frame.border_color = Color(0.57, 0.64, 0.71, 0.92)
	frame.set_border_width_all(1)
	frame.content_margin_left = 26
	frame.content_margin_top = 22
	frame.content_margin_right = 26
	frame.content_margin_bottom = 22
	panel.add_theme_stylebox_override("panel", frame)
	panel.position = Vector2(325, 190)
	panel.size = Vector2(630, 458)
	add_child(panel)

	var layout := VBoxContainer.new()
	layout.add_theme_constant_override("separation", 14)
	panel.add_child(layout)

	_title = Label.new()
	_title.add_theme_font_size_override("font_size", 25)
	layout.add_child(_title)

	_body = Label.new()
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_body.add_theme_font_size_override("font_size", 20)
	layout.add_child(_body)

	_volume = HSlider.new()
	_volume.min_value = 0.0
	_volume.max_value = 1.0
	_volume.step = 0.05
	_volume.value_changed.connect(volume_changed.emit)
	layout.add_child(_volume)

	var close_button := Button.new()
	close_button.text = "返回"
	close_button.pressed.connect(dismiss)
	layout.add_child(close_button)


func present(heading: String, text: String, volume := -1.0) -> void:
	_title.text = heading
	_body.text = text
	_volume.visible = volume >= 0.0
	if _volume.visible:
		_volume.set_value_no_signal(volume)
	show()


func dismiss() -> void:
	hide()
	closed.emit()
