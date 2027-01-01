extends SceneTree
## Use an isolated profile, as in bench_slots.gd. No live settings files
## are touched. Re-read the file to check what a subsequent launch sees.
const Bench := preload("bench_slots.gd")
const Preferences := preload("res://system/settings.gd")
const Favorites := preload("res://formal/ui/progress_favorites.gd")
const PERSONAL := {"active": "personal"}
const PATH := "user://test-personal.cfg"
const OTHER := "user://test-cleared.cfg"
var _errors := 0


func _initialize() -> void:
	if not Bench.isolated() or FileAccess.file_exists(PATH) or FileAccess.file_exists(OTHER):
		printerr("Refusing to write outside a fresh WinglessBench- test profile")
		quit(2)
		return
	_settings()
	_favorites()
	print("Preferences and favorites ", "PASS" if _errors == 0 else "FAIL")
	quit(0 if _errors == 0 else 1)


func _check(ok: bool, note: String) -> void:
	if not ok:
		printerr("FAIL ", note)
		_errors += 1


func _settings() -> void:
	var panel := Preferences.new()
	var initial := panel.settings_snapshot()
	panel.apply_settings(initial)
	_check(panel.settings_snapshot() == initial, "round trip changed a default preference")
	for input: float in [-0.5, 0.0, 0.41, 0.753, 2.0]:
		panel.apply_settings({"dialogue_transparency": input})
		_check(panel.settings_snapshot().dialogue_transparency == clampf(input, 0.0, 0.75), "opacity bounds")
	panel.apply_settings(initial)
	panel.apply_settings({"bindings": 1, "ask_overwrite": 0, "show_name": 1,
		"text_size": NAN, "brightness": INF, "quick_count": 5, "font_family": []})
	var current := panel.settings_snapshot()
	_check(Preferences.Bindings.valid(current.bindings), "malformed bindings replaced the keyboard map")
	for key in ["ask_overwrite", "show_name", "text_size", "brightness", "quick_count", "font_family"]:
		_check(is_same(current[key], initial[key]), "unexpected setting change for " + key)
	panel.apply_settings({"dialogue_notes": false, "note_mode": "unknown"})
	current = panel.settings_snapshot()
	_check(current.note_mode == "关闭" and not current.dialogue_notes, "legacy note preference lost")
	var custom := Preferences.Bindings.swap(initial.bindings, "keyboard", 0, KEY_V)
	panel.apply_settings({"bindings": custom, "ask_overwrite": false, "brightness": 2.0,
		"quick_count": 12, "note_mode": "仅图标", "dialogue_notes": false})
	custom.keyboard[0] = KEY_Z
	current = panel.settings_snapshot()
	_check(current.bindings is Dictionary and current.bindings.keyboard[0] == KEY_V
		and not current.ask_overwrite and current.quick_count == 12 and is_equal_approx(current.brightness, 1.2)
		and current.dialogue_notes and current.note_mode == "仅图标", "valid preferences or binding isolation")
	var invalid := {
		"keyboard": [KEY_ALT, KEY_META, KEY_UNKNOWN, KEY_SPECIAL, KEY_F35 + 1, KEY_A | KEY_MASK_CTRL,
			0xd800, 0x110000, 9223372036854775807, -2, KEY_BACKSPACE, KEY_ESCAPE, KEY_F1, KEY_NONE],
		"gamepad": [-2, JOY_BUTTON_B, Preferences.Bindings.PAD_NAMES.size()]
	}
	for device: String in invalid:
		for code: int in invalid[device]:
			var bad := Preferences.Bindings.swap(initial.bindings, device, 0, code)
			panel.apply_settings({"bindings": bad, "text_size": initial.text_size})
			_check(not Preferences.Bindings.valid(bad) and panel.settings_snapshot().bindings == current.bindings,
				"accepted invalid %s binding %d" % [device, code])
	for code: int in ["你".unicode_at(0), KEY_JIS_KANA, KEY_KP_ENTER, KEY_SHIFT, KEY_CTRL, KEY_F35, KEY_F11, -1]:
		var mapping := Preferences.Bindings.swap(current.bindings, "keyboard", 0, code)
		_check(Preferences.Bindings.valid(mapping), "rejected keyboard binding %d" % code)
	_check(Preferences.Bindings.valid(Preferences.Bindings.swap(current.bindings, "gamepad", 0, -1)),
		"rejected multiple unbound buttons")
	panel.free()


func _favorites() -> void:
	var first := Favorites.new()
	var second := Favorites.new()
	var config := ConfigFile.new()
	config.set_value("audio", "master_volume", 72)
	config.set_value("formal_ui", "favorites", {"existing": true})
	_check(config.save(PATH) == OK and first.apply_mode(PERSONAL, PATH) and second.apply_mode(PERSONAL, PATH),
		"load separate views of the same preferences")
	# Both views offer Add, then both offer Remove. Never turn the second
	# request into the opposite action if the first one has already saved it.
	_check(first.toggle("line") and first.toggle("art") and second.toggle("line")
		and second.marks == {"line": true, "existing": true, "art": true}, "repeat add or concurrent edits")
	_check(first.toggle("line") and second.toggle("line") and not second.marks.has("line"), "repeat remove")
	_check(config.load(PATH) == OK and config.get_value("audio", "master_volume") == 72
		and config.get_value("formal_ui", "favorites") == {"existing": true, "art": true}, "unrelated fields")
	_check(not first.apply_mode({"active": "personal", "busy": true}, PATH)
		and not first.toggle("busy"), "write during mode transition")
	_check(first.apply_mode({"active": "cleared"}, OTHER) and first.marks.is_empty()
		and first.toggle("other") and first.apply_mode(PERSONAL, PATH)
		and first.marks == {"existing": true, "art": true}, "domain isolation")
	config.set_value("formal_ui", "favorites", "bad")
	_check(config.save(OTHER) == OK, "malformed entry setup")
	var before := FileAccess.get_file_as_bytes(OTHER)
	var cleared := {"active": "cleared"}
	first.apply_mode(cleared, OTHER)
	_check(first.marks.is_empty() and not first.toggle("new")
		and FileAccess.get_file_as_bytes(OTHER) == before, "malformed favorites overwritten")
	config.set_value("formal_ui", "favorites", {"repaired": true})
	_check(config.save(OTHER) == OK and first.apply_mode(cleared, OTHER)
		and first.marks == {"repaired": true}, "re-read repaired preferences")
	var typed: Dictionary[String, int] = {"old": 1}
	config.set_value("formal_ui", "favorites", typed)
	_check(config.save(OTHER) == OK and first.toggle("new")
		and first.marks.get("new") is bool and first.marks.get("old") == 1, "typed legacy favorites")
	_check(first.apply_mode({}, "") and first.marks.is_empty() and not first.toggle("lost"),
		"unavailable mode retained the previous favorites")
