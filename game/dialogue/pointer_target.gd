extends Control

signal hover_requested
signal down_requested
signal activated
signal visual_state_changed(state: int)

enum State { REST, HOVER, DOWN }

var _inside := false
var _armed := false


func _ready() -> void:
	mouse_default_cursor_shape = CURSOR_POINTING_HAND
	mouse_entered.connect(_enter)
	mouse_exited.connect(_leave)
	get_window().focus_exited.connect(_leave)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if Rect2(Vector2.ZERO, size).has_point(event.position):
			_enter()
		else:
			_leave()
		return

	if event is not InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT:
		return

	var inside: bool = Rect2(Vector2.ZERO, size).has_point(event.position)
	if not inside:
		_leave()
	elif event.pressed:
		_enter()
		if not _armed:
			_armed = true
			visual_state_changed.emit(State.DOWN)
			down_requested.emit()
	elif _armed:
		_armed = false
		visual_state_changed.emit(State.HOVER)
		activated.emit()
	accept_event()


func _enter() -> void:
	if _inside:
		return
	_inside = true
	visual_state_changed.emit(State.HOVER)
	hover_requested.emit()


func _leave() -> void:
	if not _inside and not _armed:
		return
	_inside = false
	_armed = false
	visual_state_changed.emit(State.REST)
