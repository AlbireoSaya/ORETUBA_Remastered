extends RefCounted
## Keep the existing favorite setting in the file for the committed progress mode.

const SECTION := "formal_ui"
const KEY := "favorites"

var marks: Dictionary = {}
var _settings_path := ""
var _busy := false
var _load_failed := false


func apply_mode(state: Dictionary, settings_path: String) -> bool:
	_busy = state.get("busy") == true
	if _busy:
		return false
	var path := settings_path if state.get("active") in ["personal", "cleared"] else ""
	var changed := path != _settings_path
	if not changed and not _load_failed:
		return false
	_settings_path = path
	var loaded: Variant = _read_marks(_open_config()) if not path.is_empty() else {}
	_load_failed = loaded == null
	if _load_failed and not changed:
		return false
	marks = {} if _load_failed else loaded
	return true


func toggle(key: String) -> bool:
	if _busy or _settings_path.is_empty():
		return false
	var config := _open_config()
	var revised: Variant = _read_marks(config)
	if revised == null:
		_load_failed = true
		return false
	# Apply the action offered by this view to the latest file. If a
	# different window already performed it, just adopt its changes.
	var remove := marks.has(key)
	if revised.has(key) == remove:
		if remove:
			revised.erase(key)
		else:
			revised[key] = true
		config.set_value(SECTION, KEY, revised)
		if not preload("res://system/persist.gd").commit(config, _settings_path):
			return false
	_load_failed = false
	marks = revised
	return true


func _open_config() -> ConfigFile:
	var config := ConfigFile.new()
	var status := config.load(_settings_path)
	return config if status == OK or (status == ERR_FILE_NOT_FOUND and not FileAccess.file_exists(_settings_path)) else null


func _read_marks(config: ConfigFile) -> Variant:
	var value: Variant = config.get_value(SECTION, KEY, {}) if config != null else null
	if not value is Dictionary:
		return null
	if value.is_typed():
		# A typed dictionary from a hand-edited config may reject string
		# keys or boolean values. Copy existing entries without coercion.
		var copy := {}
		copy.merge(value)
		return copy
	return value
