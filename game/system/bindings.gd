extends RefCounted

const TITLES := ["推进对话","隐藏对话框","自动阅读","按住快进","开关快进","重听语音","台词日志","截图","存档","读档","快速存档","快速读档","打开流程图","设置","前一选项","后一选项","收藏台词","全屏","快捷菜单"]
const KEYS := [KEY_ENTER, KEY_SPACE, KEY_A, KEY_CTRL, KEY_S, KEY_R, KEY_L, KEY_P, KEY_F5, KEY_F6, KEY_F7, KEY_F8, KEY_F, KEY_C, KEY_PAGEUP, KEY_PAGEDOWN, KEY_B, KEY_F11, KEY_F10]
const PAD := [JOY_BUTTON_A, JOY_BUTTON_Y, JOY_BUTTON_X, JOY_BUTTON_RIGHT_SHOULDER, JOY_BUTTON_LEFT_SHOULDER, -1, JOY_BUTTON_DPAD_UP, JOY_BUTTON_BACK, JOY_BUTTON_DPAD_LEFT, JOY_BUTTON_DPAD_RIGHT, JOY_BUTTON_LEFT_STICK, JOY_BUTTON_RIGHT_STICK, JOY_BUTTON_DPAD_DOWN, JOY_BUTTON_START, -1, -1, -1, -1, -1]
const PAD_NAMES := ["A","B","X","Y","视图","主页","菜单","L3","R3","LB","RB","上","下","左","右","分享","P1","P2","P3","P4","触控板"]

static func defaults() -> Dictionary:
	return {"keyboard":KEYS.duplicate(), "gamepad":PAD.duplicate()}


static func assignable(device: String, code: int) -> bool:
	if device == "gamepad":
		return code >= 0 and code < PAD_NAMES.size() and code != JOY_BUTTON_B
	if device != "keyboard" or code in [KEY_ESCAPE, KEY_F1, KEY_BACKSPACE, KEY_ALT, KEY_META]:
		return false
	# OS.get_keycode_string treats unrecognized values as Unicode. Reject
	# invalid scalars, modifier masks and gaps in Godot 4.7's special keys.
	if code < KEY_SPECIAL:
		return code >= KEY_SPACE and code <= 0x10ffff and not (code >= 0x7f and code <= 0x9f) \
				and not (code >= 0xd800 and code <= 0xdfff)
	return (code >= KEY_ESCAPE and code <= KEY_F35) or code in [KEY_MENU, KEY_HYPER, KEY_HELP] \
			or (code >= KEY_BACK and code <= KEY_VOLUMEUP) or (code >= KEY_MEDIAPLAY and code <= KEY_JIS_KANA) \
			or (code >= KEY_KP_MULTIPLY and code <= KEY_KP_9)


static func shortcut_event(event: InputEvent) -> bool:
	if event is InputEventKey:
		# Ctrl itself can be bound. It must not activate other shortcuts.
		return event.keycode != KEY_NONE and not event.alt_pressed and not event.meta_pressed \
				and (not event.ctrl_pressed or event.keycode == KEY_CTRL)
	# -1 in a saved mapping means unbound. Never look it up as a button.
	return event is InputEventJoypadButton and event.button_index >= 0


static func valid(values: Variant) -> bool:
	if not values is Dictionary:
		return false
	for device: String in ["keyboard","gamepad"]:
		var codes: Variant = values.get(device)
		if not codes is Array or codes.size() != TITLES.size():
			return false
		for code: Variant in codes:
			if not code is int or (code != -1 and (not assignable(device, code) or codes.count(code) != 1)):
				return false
	return true


static func describe(device: String, code: int) -> String:
	if code < 0:
		return "未设置"
	if device == "gamepad":
		return PAD_NAMES[code] if code < PAD_NAMES.size() else "按键 %d" % code
	return OS.get_keycode_string(code as Key)


static func swap(mapping: Dictionary, device: String, index: int, code: int) -> Dictionary:
	var updated := mapping.duplicate(true)
	var other: int = updated[device].find(code) if code >= 0 else -1
	if other >= 0:
		updated[device][other] = updated[device][index]
	updated[device][index] = code
	return updated
