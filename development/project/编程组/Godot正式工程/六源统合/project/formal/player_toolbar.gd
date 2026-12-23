extends RefCounted

const SCENE_PROMPTS := ["ot.chapter01_scskip", "ot.14a_scskip"]

var automatic := false
var _captured_pointers: Dictionary = {}


func synchronize(state: Dictionary, held: Dictionary, playing: bool) -> void:
	var action: Dictionary = state.get("action", {})
	var next: bool = playing and state.get("kind") == "action" and action.get("command") not in SCENE_PROMPTS
	if next and not automatic:
		for gesture: String in held:
			if gesture.begins_with("mouse-") or gesture.begins_with("touch-"):
				_captured_pointers[gesture] = true
	automatic = next


func toolbar_available(cinematic: bool, chapter_choice: bool) -> bool:
	return not (automatic or cinematic or chapter_choice)


func capture_pointer(event: InputEvent, gesture: String) -> bool:
	if gesture.is_empty() or not (event is InputEventMouseButton or event is InputEventScreenTouch):
		return false
	if event.is_pressed():
		if automatic:
			_captured_pointers[gesture] = true
		return false
	return _captured_pointers.erase(gesture)


func hits_toolbar_button(toolbar: Control, event: InputEvent) -> bool:
	var pointer := event as InputEventMouseButton
	if pointer == null:
		return false
	for child: Node in toolbar.get_children():
		var button := child as BaseButton
		if button == null:
			continue
		# Hidden controls retain their layout. Reserve the old buttons, not the gap,
		# so a chapter-card click there cannot skip a stage wait accidentally.
		var local := button.get_global_transform_with_canvas().affine_inverse() * pointer.position
		if Rect2(Vector2.ZERO, button.size).has_point(local):
			return true
	return false


func is_reading_key(event: InputEvent, focus: Control, next: BaseButton) -> bool:
	var key := event as InputEventKey
	return (key != null and key.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]
		and (focus == next or not focus is BaseButton))


func clear_pointers() -> void:
	_captured_pointers.clear()
