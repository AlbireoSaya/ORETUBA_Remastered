extends HSlider
## A pointer drag previews a position. Only its own release can seek.
signal seek_requested(seconds: float)

var dragging := false
var _start := 0.0
var _ignore_motion := false


func _ready() -> void:
	drag_started.connect(_begin)
	drag_ended.connect(_end)
	value_changed.connect(_changed)
	get_window().focus_exited.connect(cancel_drag)


func _begin() -> void:
	_start = value
	_ignore_motion = false
	dragging = true


func _end(changed: bool) -> void:
	if not dragging:
		return
	dragging = false
	if changed:
		_changed(value)


func _changed(seconds: float) -> void:
	# Direction keys and the wheel change the value without starting a drag.
	if not dragging and editable and is_visible_in_tree() and can_process():
		seek_requested.emit(seconds)


func cancel_drag() -> void:
	if dragging:
		dragging = false
		_ignore_motion = true
		set_value_no_signal(_start)


func _notification(what: int) -> void:
	if not dragging:
		return
	match what:
		NOTIFICATION_PAUSED, NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_EXIT_TREE:
			cancel_drag()
		NOTIFICATION_VISIBILITY_CHANGED:
			if not is_visible_in_tree():
				cancel_drag()


func _gui_input(event: InputEvent) -> void:
	if event.is_canceled():
		cancel_drag()
		accept_event()
	elif event is InputEventMouseMotion:
		if (event.button_mask & MOUSE_BUTTON_MASK_LEFT) == 0:
			cancel_drag()
		# The native slider can still hold mouse capture after interruption.
		if _ignore_motion:
			accept_event()
