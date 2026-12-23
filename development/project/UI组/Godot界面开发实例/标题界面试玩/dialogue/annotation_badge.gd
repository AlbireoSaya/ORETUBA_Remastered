extends "res://dialogue/pointer_target.gd"

const INK = preload("res://dialogue/annotation_badge.gdshader")
const NOISE = preload("res://dialogue/assets/ink_noise.png")

var _ink: ShaderMaterial
var _question: Label


func _ready() -> void:
	super._ready()
	var panel := ColorRect.new()
	panel.name = "Ink"
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_ink = ShaderMaterial.new()
	_ink.shader = INK
	_ink.set_shader_parameter("noise_tex", NOISE)
	_ink.set_shader_parameter("box_size", size)
	panel.material = _ink
	add_child(panel)

	_question = Label.new()
	_question.name = "QuestionMark"
	_question.text = "?"
	_question.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_question.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_question.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_question.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_question.add_theme_font_size_override("font_size", 25)
	_question.add_theme_color_override("font_outline_color", Color("#111217"))
	_question.add_theme_constant_override("outline_size", 2)
	add_child(_question)
	visual_state_changed.connect(_set_visual)
	visibility_changed.connect(_reset_when_hidden)
	_set_visual(State.REST)


func _set_visual(state: int) -> void:
	_ink.set_shader_parameter("state", state)
	_question.position.y = 1.0 if state == State.DOWN else -1.0
	_question.modulate = Color("#e9e5e3") if state == State.DOWN else Color.WHITE


func _reset_when_hidden() -> void:
	if not is_visible_in_tree():
		_leave()
