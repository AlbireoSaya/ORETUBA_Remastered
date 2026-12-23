extends Button
## Retain native keyboard activation, toggle groups and disabled behavior.

var normal_skin: StyleBox
var selected_skin: StyleBox
var held_skin: StyleBox
var selection_mark: Texture2D
var _mouse_armed := false


func _ready() -> void:
	button_down.connect(_show_held)
	button_up.connect(_show_rest)
	mouse_exited.connect(_cancel_mouse_press)
	get_window().focus_exited.connect(_cancel_mouse_press)
	visibility_changed.connect(_reset_hidden)



func _draw() -> void:
	if selection_mark and toggle_mode and button_pressed and not disabled:
		draw_texture_rect(selection_mark, Rect2(1.0, 2.0, 5.0, size.y - 4.0), false)

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if _mouse_armed and not Rect2(Vector2.ZERO, size).has_point(event.position):
			_cancel_mouse_press()
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		var inside := Rect2(Vector2.ZERO, size).has_point(event.position)
		if not inside:
			_cancel_mouse_press()
		_mouse_armed = event.pressed and inside and not disabled


func _show_held() -> void:
	# A selected toggle uses the native "normal" style while held.
	add_theme_stylebox_override("normal", held_skin)
	add_theme_stylebox_override("pressed", held_skin)


func _show_rest() -> void:
	add_theme_stylebox_override("normal", normal_skin)
	add_theme_stylebox_override("pressed", selected_skin)


func _cancel_mouse_press() -> void:
	if not _mouse_armed:
		return
	_mouse_armed = false
	if not disabled:
		# Disabling clears the native press attempt without toggling selection.
		disabled = true
		disabled = false
	_show_rest()


func _reset_hidden() -> void:
	if not is_visible_in_tree():
		_cancel_mouse_press()
		_show_rest()
