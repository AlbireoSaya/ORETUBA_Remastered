extends ScrollContainer
## The scrollbar keeps its native drag and focus behavior. Wheel input only
## changes the destination, which is animated from the displayed offset.

const WHEEL_STEP := 74.0
const SCROLL_SECONDS := 0.17

var _destination := 0.0
var _animation: Tween


func _ready() -> void:
	horizontal_scroll_mode = SCROLL_MODE_DISABLED
	mouse_force_pass_scroll_events = false
	var bar := get_v_scroll_bar()
	var h = preload("res://formal/ui/h12.gd")
	var rail := h.box(Color("#708b9b1f"),Color.TRANSPARENT,0,2)
	rail.content_margin_left = 4
	rail.content_margin_right = 4
	bar.add_theme_stylebox_override("scroll",rail)
	bar.add_theme_stylebox_override("scroll_focus",rail)
	for state in ["grabber","grabber_highlight","grabber_pressed"]:
		var handle := h.box(Color("#6789a5") if state=="grabber" else h.INK,Color.TRANSPARENT,0,2)
		handle.content_margin_top = 12
		handle.content_margin_bottom = 12
		bar.add_theme_stylebox_override(state,handle)
	# A press on the native bar replaces any ongoing wheel acceleration.
	bar.gui_input.connect(_on_scrollbar_input)
	visibility_changed.connect(_on_visibility_changed)


func _gui_input(event: InputEvent) -> void:
	if not event is InputEventMouseButton:
		return
	if event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return
	accept_event()
	if not event.pressed:
		return
	var direction := -1.0 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0
	var step: float = WHEEL_STEP * get_meta("wheel_scale",1.0) * (event.factor if event.factor > 0.0 else 1.0) * direction
	var current := get_v_scroll_bar().value
	var anchor := current
	if _animation and signf(_destination - current) == signf(step):
		anchor = _destination
	scroll_to_offset(anchor + step, true)


func scroll_to_offset(offset: float, animated: bool = false) -> void:
	var bar := get_v_scroll_bar()
	var target := clampf(offset, bar.min_value, maxf(bar.min_value, bar.max_value - bar.page))
	if animated and _animation and is_equal_approx(_destination, target):
		return
	stop_scroll()
	_destination = target
	if not animated or get_meta("reduce_motion",false) or is_equal_approx(bar.value, target):
		bar.value = target
		return
	_animation = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_animation.tween_property(bar, "value", target, SCROLL_SECONDS)
	_animation.finished.connect(_forget_animation)


func stop_scroll() -> void:
	if _animation:
		_animation.kill()
		_animation = null
	_destination = get_v_scroll_bar().value


func _forget_animation() -> void:
	_animation = null


func _on_scrollbar_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
			stop_scroll()
		elif event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			_gui_input(event)


func _on_visibility_changed() -> void:
	if not is_visible_in_tree():
		stop_scroll()
