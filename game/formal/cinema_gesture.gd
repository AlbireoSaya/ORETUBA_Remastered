extends RefCounted


static func is_confirm(event: InputEvent) -> bool:
	if event is InputEventKey:
		return event.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE]
	if event is InputEventMouseButton:
		return event.button_index == MOUSE_BUTTON_LEFT
	if event is InputEventJoypadButton:
		return event.button_index in [JOY_BUTTON_A, JOY_BUTTON_START]
	return false


static func physical_key(event: InputEvent) -> String:
	if event is InputEventKey:
		var code: int = event.physical_keycode if event.physical_keycode != 0 else event.keycode
		return "key-%s-%s" % [event.device, code]
	if event is InputEventMouseButton:
		if event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN,
				MOUSE_BUTTON_WHEEL_LEFT, MOUSE_BUTTON_WHEEL_RIGHT]:
			return "mouse-%s-%s" % [event.device, event.button_index]
	if event is InputEventJoypadButton:
		return "joy-%s-%s" % [event.device, event.button_index]
	if event is InputEventScreenTouch:
		return "touch-%s-%s" % [event.device, event.index]
	return ""


static func clear_joypad(gestures: Dictionary, device: int) -> void:
	# Match the complete device part, so dropping pad 1 leaves pad 10 alone.
	var prefix := "joy-%d-" % device
	for key: String in gestures.keys():
		if key.begins_with(prefix):
			gestures.erase(key)
