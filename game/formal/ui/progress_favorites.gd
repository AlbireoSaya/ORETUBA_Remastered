extends RefCounted
## Keep the existing favorite setting in the file for the committed progress mode.

const SECTION := "formal_ui"
const KEY := "favorites"

var marks: Dictionary = {}
var _settings_path := ""
var _busy := false


func apply_mode(state: Dictionary, settings_path: String) -> bool:
	_busy = state.get("busy") == true
	if _busy:
		return false
	var path := settings_path if state.get("active") in ["personal", "cleared"] else ""
	if path == _settings_path:
		return false
	_settings_path = path
	marks = _read_marks(_open_config()) if not path.is_empty() else {}
	return true


func toggle(key: String) -> bool:
	if _busy or _settings_path.is_empty():
		return false
	var config := _open_config()
	if config == null:
		return false
	var revised := _read_marks(config)
	if revised.has(key):
		revised.erase(key)
	else:
		revised[key] = true
	config.set_value(SECTION, KEY, revised)
	if not preload("res://system/persist.gd").commit(config, _settings_path):
		return false
	marks = revised
	return true


func _open_config() -> ConfigFile:
	var config := ConfigFile.new()
	var status := config.load(_settings_path)
	return config if status == OK or status == ERR_FILE_NOT_FOUND else null


func _read_marks(config: ConfigFile) -> Dictionary:
	var value: Variant = config.get_value(SECTION, KEY, {}) if config != null else {}
	return value if value is Dictionary else {}
