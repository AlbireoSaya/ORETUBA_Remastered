extends RefCounted

const CANVAS := Vector2(1280, 720)
const DIALOGUE := Rect2(330, 555, 930, 155)
# Coordinates here are local to the original right-side message board.
const CHILD_RECTS := [Rect2(43, -41, 216, 35), Rect2(35, 16, 888, 103),
	Rect2(697, 120, 83, 34), Rect2(793, 120, 97, 34)]

var _story: Control
var _controls: Array[Control]
var _common: Array[Dictionary] = []
var _common_panel: StyleBox
var _common_name_color: Color
var _common_body_size: int
var _np_panel := StyleBoxFlat.new()
var _np_name := StyleBoxFlat.new()
var _active := false


func configure(story: Control, panel: Control, speaker: Label, message: RichTextLabel,
		replay: Button, next: Button) -> void:
	_story = story
	_controls = [panel, speaker, message, replay, next]
	_common_panel = panel.get_theme_stylebox("panel")
	_common_name_color = speaker.get_theme_color("font_color")
	_common_body_size = message.get_theme_font_size("normal_font_size")
	for control: Control in _controls:
		var anchors := []
		var offsets := []
		for side: int in range(4):
			anchors.append(control.get_anchor(side))
			offsets.append(control.get_offset(side))
		_common.append({"anchors": anchors, "offsets": offsets, "scale": control.scale})
	for box: StyleBoxFlat in [_np_panel, _np_name]:
		box.bg_color = Color(0.028, 0.035, 0.038, 0.52)
		box.border_color = Color(0.93, 0.95, 0.96, 0.85)
		box.set_border_width_all(1)
	for side: int in [SIDE_LEFT, SIDE_RIGHT]:
		_np_name.set_content_margin(side, 13.0)
	_story.resized.connect(_fit)


func set_active(active: bool) -> void:
	if active == _active:
		return
	_active = active
	if not _active:
		for index: int in range(_controls.size()):
			var control := _controls[index]
			var state := _common[index]
			control.scale = state.scale
			for side: int in range(4):
				control.set_anchor(side, state.anchors[side])
			for side: int in range(4):
				control.set_offset(side, state.offsets[side])
		_controls[0].add_theme_stylebox_override("panel", _common_panel)
		_controls[1].remove_theme_stylebox_override("normal")
		_controls[1].add_theme_color_override("font_color", _common_name_color)
		_controls[2].add_theme_font_size_override("normal_font_size", _common_body_size)
		return
	_controls[0].add_theme_stylebox_override("panel", _np_panel)
	_controls[1].add_theme_stylebox_override("normal", _np_name)
	_controls[1].add_theme_color_override("font_color", Color.WHITE)
	_controls[2].add_theme_font_size_override("normal_font_size", 22)
	for control: Control in _controls:
		control.set_anchors_preset(Control.PRESET_TOP_LEFT)
	for index: int in range(CHILD_RECTS.size()):
		var rect: Rect2 = CHILD_RECTS[index]
		var control := _controls[index + 1]
		control.position = rect.position
		control.size = rect.size
	_fit()


func _fit() -> void:
	if not _active:
		return
	var factor := minf(_story.size.x / CANVAS.x, _story.size.y / CANVAS.y)
	if factor <= 0.0:
		return
	var canvas_origin := (_story.size - CANVAS * factor) * 0.5
	var panel := _controls[0]
	panel.scale = Vector2.ONE * factor
	panel.position = canvas_origin + DIALOGUE.position * factor
	panel.size = DIALOGUE.size
