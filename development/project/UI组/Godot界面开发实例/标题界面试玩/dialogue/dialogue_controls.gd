extends Control

signal hover_requested
signal down_requested
signal action_requested(action: String)

const PointerTarget = preload("res://dialogue/pointer_target.gd")
const ICONS = preload("res://dialogue/assets/dialogue_icons_r02.png")
const SELECTED_STAR = preload("res://dialogue/assets/star_selected.png")
const HINT_SHADER = preload("res://dialogue/name_hint.gdshader")
const CELL := Vector2(96.0, 107.0)
const ICON_SIZE := Vector2(68.0, 68.0)
const HINT_SIZE := Vector2(78.0, 30.0)
const TILE := 192
const ACTIONS := ["重听", "收藏", "自动", "快进"]

var _buttons: Array[Control] = []
var _icons: Array[TextureRect] = []
var _states: Array[int] = [0, 0, 0, 0]
var _normal_atlases: Array[AtlasTexture] = []
var _solid_star_atlases: Array[AtlasTexture] = []
var _favorite := false
var _mode := ""
var _hint: ColorRect
var _hint_text: Label
var _hint_owner := -1


func _ready() -> void:
	for index in ACTIONS.size():
		for state in 3:
			var col := (index % 2) + 2 * state
			var row := index >> 1
			_normal_atlases.append(_tile(ICONS, col, row))
	for col in 2:
		_solid_star_atlases.append(_tile(SELECTED_STAR, col, 0))

	for index in ACTIONS.size():
		var button := PointerTarget.new()
		button.name = "Action%d" % index
		button.position = Vector2(index % 2, index >> 1) * CELL
		button.size = CELL
		button.hover_requested.connect(hover_requested.emit)
		button.down_requested.connect(down_requested.emit)
		button.activated.connect(_on_action.bind(index))
		button.visual_state_changed.connect(_update_state.bind(index))
		add_child(button)
		_buttons.append(button)

		var icon := TextureRect.new()
		icon.name = "Icon"
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		icon.position = (CELL - ICON_SIZE) * 0.5
		icon.size = ICON_SIZE
		button.add_child(icon)
		_icons.append(icon)
		_refresh_icon(index)

	_hint = ColorRect.new()
	_hint.name = "NameHint"
	_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hint.size = HINT_SIZE
	_hint.material = ShaderMaterial.new()
	_hint.material.shader = HINT_SHADER
	_hint.material.set_shader_parameter("box_size", HINT_SIZE)
	_hint.hide()
	add_child(_hint)

	_hint_text = Label.new()
	_hint_text.size = HINT_SIZE
	_hint_text.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hint_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_hint_text.add_theme_font_size_override("font_size", 19)
	_hint_text.add_theme_color_override("font_color", Color.WHITE)
	_hint_text.add_theme_color_override("font_outline_color", Color.BLACK)
	_hint_text.add_theme_constant_override("outline_size", 2)
	_hint.add_child(_hint_text)


func set_selection(favorite: bool, mode: String) -> void:
	_favorite = favorite
	_mode = mode
	for index in _icons.size():
		_refresh_icon(index)


func _tile(atlas: Texture2D, x: int, y: int) -> AtlasTexture:
	var tile := AtlasTexture.new()
	tile.atlas = atlas
	tile.region = Rect2(x * TILE, y * TILE, TILE, TILE)
	tile.filter_clip = true
	return tile


func _update_state(state: int, index: int) -> void:
	_states[index] = state
	_refresh_icon(index)
	if state == PointerTarget.State.REST:
		if _hint_owner == index:
			_hint_owner = -1
			_hint.hide()
	else:
		_hint_owner = index
		var pressed := state == PointerTarget.State.DOWN
		var inset := Vector2.ONE if pressed else Vector2.ZERO
		_hint.size = HINT_SIZE - inset * 2.0
		_hint_text.size = _hint.size
		_hint.material.set_shader_parameter("box_size", _hint.size)
		_hint.material.set_shader_parameter("pressed", pressed)
		_hint.position = _buttons[index].position + Vector2(
			(CELL.x - HINT_SIZE.x) * 0.5, -35.0 if index < 2 else CELL.y + 6.0) + inset
		_hint_text.text = ACTIONS[index]
		_hint.show()


func _refresh_icon(index: int) -> void:
	var state := _states[index]
	if index == 1 and _favorite:
		_icons[index].texture = _solid_star_atlases[1 if state == PointerTarget.State.DOWN else 0]
	else:
		if index >= 2 and ACTIONS[index] == _mode and state == PointerTarget.State.REST:
			state = PointerTarget.State.HOVER
		_icons[index].texture = _normal_atlases[index * 3 + state]


func _on_action(index: int) -> void:
	action_requested.emit(ACTIONS[index])
