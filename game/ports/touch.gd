extends Node
## Emit one pointer stream for the existing desktop controls. Gestures start
## as taps, turn into left drags beyond the slop, or become a single right click.
const HOLD_MS := 480
const SLOP := 15.0
const TOUCH_DEVICE := -1

var _touches := {}
var _finger := -1
var _down := Vector2.ZERO
var _last := Vector2.ZERO
var _start_ms := 0
var _tap_frame := -1
var _dragging := false
var _two_fingers := false
var _cancelled := false
var _double := false
var _paused_by_us := false
var _prior_emulation := true
var _release_pending: Script


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_process(false)
	_prior_emulation = Input.is_emulating_mouse_from_touch()
	Input.set_emulate_mouse_from_touch(false)
	get_window().child_entered_tree.connect(_raise)
	get_window().window_input.connect(_popup_input)
	_raise(self)


func _raise(_node: Node) -> void:
	_move_last.call_deferred()


func _move_last() -> void:
	if is_inside_tree() and get_index() != get_parent().get_child_count() - 1:
		get_parent().move_child(self, -1)


func _focused_popup() -> PopupMenu:
	for child in get_window().get_embedded_subwindows():
		if child is PopupMenu and child.visible and child.has_focus():
			return child
	return null


func _popup_input(event: InputEvent) -> void:
	# Godot forwards touches to a focused embedded menu before the root
	# receives _input. Translate them once, while still in window coordinates.
	if not (event is InputEventScreenTouch or event is InputEventScreenDrag):
		return
	if _focused_popup() != null:
		var local := event.duplicate() as InputEvent
		local.position = get_viewport().get_screen_transform().affine_inverse() * event.position
		_input(local)


func _input(event: InputEvent) -> void:
	if not (event is InputEventScreenTouch or event is InputEventScreenDrag):
		return
	get_viewport().set_input_as_handled()
	if _paused_by_us:
		return
	if event is InputEventScreenTouch:
		# Godot 4.7.2's Apple embedded backend reports touchesCancelled
		# as a release at physical (-1, -1). Letterboxing can also produce
		# negative local coordinates, so compare in window pixels.
		var touch := event as InputEventScreenTouch
		var apple_cancel := not touch.pressed and (
			get_viewport().get_final_transform() * touch.position
		).distance_squared_to(Vector2(-1, -1)) < 0.25
		if touch.is_canceled() or apple_cancel:
			_clear()
		elif event.pressed:
			_begin(event)
		elif _touches.erase(event.index):
			_end(event.position)
	elif event is InputEventScreenDrag and _touches.has(event.index):
		_move(event.index, event.position)


func _begin(event: InputEventScreenTouch) -> void:
	if _touches.is_empty():
		_finger = event.index
		_start_ms = Time.get_ticks_msec()
		_tap_frame = Engine.get_process_frames()
		_down = event.position
		_last = _down
		_double = event.double_tap
		_two_fingers = false
		_cancelled = false
	elif not _dragging:
		_two_fingers = true
		_cancelled = _cancelled or _touches.size() > 1
	_touches[event.index] = event.position


func _move(index: int, point: Vector2) -> void:
	if _two_fingers:
		_cancelled = _cancelled or point.distance_to(_touches[index]) > SLOP * 2
		return
	if index != _finger:
		return
	if not _dragging:
		if point.distance_to(_down) < SLOP:
			return
		var menu := _focused_popup()
		if menu and not Rect2(menu.position, menu.size).has_point(_down):
			return
		_dragging = true
		_motion(_down, Vector2.ZERO, false)
		_button(_down, MOUSE_BUTTON_LEFT, true)
	_motion(point, point - _last, true)
	_last = point


func _end(point: Vector2) -> void:
	if not _touches.is_empty():
		return
	if _dragging:
		_button(_last, MOUSE_BUTTON_LEFT, false)
	elif not _cancelled:
		var right := _two_fingers or Time.get_ticks_msec() - _start_ms >= HOLD_MS
		_click(_down if right else point, MOUSE_BUTTON_RIGHT if right else MOUSE_BUTTON_LEFT)
	_dragging = false
	_finger = -1


func _click(point: Vector2, button: MouseButton) -> void:
	var menu := _focused_popup()
	if menu:
		# An outside mouse press would close the popup AND activate the
		# underlying control. Dismiss only, including taps crossing an edge.
		var bounds := Rect2(menu.position, menu.size)
		if button == MOUSE_BUTTON_RIGHT or not bounds.has_point(_down) or not bounds.has_point(point):
			menu.hide.call_deferred()
			return
	_motion(point, Vector2.ZERO, false)
	_button(point, button, true)
	_button(point, button, false)


func _motion(point: Vector2, relative: Vector2, held: bool) -> void:
	var motion := InputEventMouseMotion.new()
	var transform := get_viewport().get_screen_transform()
	motion.device = TOUCH_DEVICE
	motion.position = transform * point
	motion.global_position = motion.position
	motion.relative = transform.basis_xform(relative)
	motion.button_mask = MOUSE_BUTTON_MASK_LEFT if held else 0
	Input.parse_input_event(motion)


func _button(point: Vector2, index: MouseButton, pressed: bool, cancel := false) -> void:
	var button := InputEventMouseButton.new()
	button.device = TOUCH_DEVICE
	button.position = get_viewport().get_screen_transform() * point
	button.global_position = button.position
	button.button_index = index
	button.pressed = pressed
	button.canceled = cancel
	# Only _click emits a left press after a completed single tap.
	if pressed and index == MOUSE_BUTTON_LEFT and not _dragging:
		button.set_meta(&"wingless_tap_frame", _tap_frame)
	button.double_click = pressed and index == MOUSE_BUTTON_LEFT and _double
	if pressed:
		button.button_mask = MOUSE_BUTTON_MASK_LEFT if index == MOUSE_BUTTON_LEFT else MOUSE_BUTTON_MASK_RIGHT
	Input.parse_input_event(button)


func _clear() -> void:
	if _dragging:
		# PopupMenu treats even a cancelled release over an item as a choice.
		# Release outside its bounds to drop capture without selecting an item.
		var menu := _focused_popup()
		var point := Vector2(menu.position) - Vector2.ONE if menu else _last
		_button(point, MOUSE_BUTTON_LEFT, false, true)
	_dragging = false
	_touches.clear()
	_finger = -1


func _try_release() -> void:
	# Art.release() joins all decoders. A platform memory notification
	# must not block on decoding. Poll only while a release is pending.
	var jobs: Dictionary = _release_pending.get(&"_running")
	for task in jobs.values():
		if not WorkerThreadPool.is_task_completed(task.id):
			set_process(true)
			return
	_release_pending.call(&"release")
	_release_pending = null
	set_process(false)


func _process(_delta: float) -> void:
	if _release_pending != null:
		_try_release()


func _trim_cache() -> void:
	# Reclaim speculative CPU images and inactive motion textures. The
	# visible scene, pending story state and save buffers stay live.
	if ResourceLoader.has_cached("res://formal/presentation_catalog.gd"):
		load("res://formal/presentation_catalog.gd").trim_active_cache()
	if ResourceLoader.has_cached("res://motion/asset_io.gd"):
		load("res://motion/asset_io.gd").trim_cache()
	if ResourceLoader.has_cached("res://fast/art.gd"):
		_release_pending = load("res://fast/art.gd")
		_try_release()


func _trim_after_pause(headroom: int) -> void:
	# Match the minimum headroom for background prefetch in fast/backdrop.gd.
	# Unknown memory and ordinary app switches should keep the warm cache.
	if headroom >= 0 and headroom < 256 * 1048576:
		_trim_cache()


func _notification(what: int) -> void:
	if not is_inside_tree():
		return
	if what == NOTIFICATION_WM_GO_BACK_REQUEST:
		_clear()
		for down in [true, false]:
			var key := InputEventKey.new()
			key.keycode = KEY_ESCAPE
			key.physical_keycode = KEY_ESCAPE
			key.pressed = down
			Input.parse_input_event(key)
	elif what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		_clear()
	elif what == NOTIFICATION_OS_MEMORY_WARNING:
		_trim_cache()
	elif what == NOTIFICATION_APPLICATION_PAUSED:
		_clear()
		# The OS can reclaim a background process without sending a quit
		# notification. Finish only a write the player already submitted.
		if ResourceLoader.has_cached("res://formal/progress_domain.gd"):
			load("res://formal/progress_domain.gd").finish_autosave()
		# Godot 4.7 does not forward Android's memory warnings.
		if OS.has_feature("android") and not _paused_by_us:
			_trim_after_pause(preload("res://fast/pressure.gd").headroom())
		if not get_tree().paused:
			_paused_by_us = true
			get_tree().paused = true
	elif what == NOTIFICATION_APPLICATION_RESUMED and _paused_by_us:
		_paused_by_us = false
		get_tree().paused = false


func _exit_tree() -> void:
	_clear()
	Input.set_emulate_mouse_from_touch(_prior_emulation)
