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


func is_reading_key(event: InputEvent, focus: Control) -> bool:
	var key := event as InputEventKey
	return (key != null and key.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]
		and not focus is BaseButton)


func clear_pointers() -> void:
	_captured_pointers.clear()
