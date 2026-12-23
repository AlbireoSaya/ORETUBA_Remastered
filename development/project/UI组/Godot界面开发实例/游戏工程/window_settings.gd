extends Control

const SETTINGS_PATH := "user://settings.cfg"
const DEFAULT_SIZE := Vector2i(1280, 960)
const MINIMUM_SIZE := Vector2i(640, 480)
const WINDOWED_ITEM := 0
const FULLSCREEN_ITEM := 1
const PRESET_SIZES: Array[Vector2i] = [
	Vector2i(800, 600),
	Vector2i(960, 720),
	Vector2i(1024, 768),
	DEFAULT_SIZE,
	Vector2i(1440, 1080),
	Vector2i(1600, 1200),
]

@onready var _window: Window = get_window()
@onready var _mode_option: OptionButton = $Card/WindowMode
@onready var _size_option: OptionButton = $Card/WindowSize
@onready var _close_button: Button = $Card/Close

@onready var _volume: HSlider = $Card/MasterVolume
var _pending_resize := Vector2i.ZERO
var _resize_age := 0.0
var _windowed_size := DEFAULT_SIZE
var _applying_mode := false


func _ready() -> void:
	_window.min_size = MINIMUM_SIZE
	_mode_option.add_item("窗口化", WINDOWED_ITEM)
	_mode_option.add_item("全屏", FULLSCREEN_ITEM)
	for index in PRESET_SIZES.size():
		_size_option.add_item(_format_size(PRESET_SIZES[index]), index)
	_load_settings()
	_volume.value_changed.connect(_change_volume)
	_refresh_controls()
	_window.size_changed.connect(_on_window_size_changed)
	_window.close_requested.connect(_save_settings)
	_mode_option.item_selected.connect(_select_mode)
	_size_option.item_selected.connect(_select_size)
	_size_option.get_popup().about_to_popup.connect(_refresh_available_presets)
	visibility_changed.connect(_on_visibility_changed)
	_on_visibility_changed()


func _is_fullscreen() -> bool:
	return _window.mode in [Window.MODE_FULLSCREEN, Window.MODE_EXCLUSIVE_FULLSCREEN]


func _fit_window(requested: Vector2i, use_height := false) -> Vector2i:
	var units := roundi(requested.y / 3.0 if use_height else requested.x / 4.0)
	if DisplayServer.get_name() != "headless":
		var area := DisplayServer.screen_get_usable_rect(_window.current_screen).size
		var frame := (_window.get_size_with_decorations() - _window.size).max(Vector2i.ZERO)
		units = mini(units, floori(minf((area.x - frame.x) / 4.0, (area.y - frame.y) / 3.0)))
	return Vector2i(4, 3) * maxi(MINIMUM_SIZE.x >> 2, units)


func _on_visibility_changed() -> void:
	if is_visible_in_tree():
		_refresh_controls()
		_refresh_available_presets()


func _process(delta: float) -> void:
	if _applying_mode or _window.mode != Window.MODE_WINDOWED:
		return
	var actual := _window.size
	if actual == _windowed_size:
		_pending_resize = Vector2i.ZERO
		return
	if actual != _pending_resize:
		_pending_resize = actual
		_resize_age = 0.0
	_resize_age += delta
	if _resize_age < 0.15:
		return
	var change := (actual - _windowed_size).abs()
	_apply_mode(false, _fit_window(actual, change.y * 4 > change.x * 3))
	_save_settings()


func _on_window_size_changed() -> void:
	if not _applying_mode and is_visible_in_tree():
		_refresh_controls()


func _select_mode(index: int) -> void:
	_apply_mode(index == FULLSCREEN_ITEM, _windowed_size)
	_save_settings()


func _select_size(index: int) -> void:
	if not _is_fullscreen() and index >= 0 and index < PRESET_SIZES.size():
		_apply_mode(false, PRESET_SIZES[index])
		_save_settings()


func _apply_mode(fullscreen: bool, windowed_size: Vector2i) -> void:
	# Windows can report intermediate sizes while switching window styles.
	_applying_mode = true
	_window.content_scale_size = Vector2i(1280, 720) if fullscreen else DEFAULT_SIZE
	if fullscreen:
		_window.mode = Window.MODE_FULLSCREEN
	else:
		_window.mode = Window.MODE_WINDOWED
		_windowed_size = _fit_window(windowed_size)
		_window.size = _windowed_size
		if DisplayServer.get_name() != "headless":
			var area := DisplayServer.screen_get_usable_rect(_window.current_screen)
			var border := _window.position - _window.get_position_with_decorations()
			var end := area.end - _window.get_size_with_decorations()
			_window.position = _window.get_position_with_decorations().clamp(area.position, end.max(area.position)) + border
	_applying_mode = false
	_on_window_size_changed()
	_refresh_available_presets()


func _refresh_controls() -> void:
	var fullscreen := _is_fullscreen()
	_mode_option.select(FULLSCREEN_ITEM if fullscreen else WINDOWED_ITEM)
	_size_option.disabled = fullscreen
	_size_option.focus_mode = Control.FOCUS_NONE if fullscreen else Control.FOCUS_ALL
	_mode_option.focus_next = ^"../Close" if fullscreen else ^"../WindowSize"
	_close_button.focus_previous = ^"../WindowMode" if fullscreen else ^"../WindowSize"

	var index := PRESET_SIZES.find(_windowed_size)
	var custom_index := PRESET_SIZES.size()
	if index >= 0:
		if _size_option.item_count > custom_index:
			_size_option.remove_item(custom_index)
		_size_option.select(index)
	else:
		var label := "自定义 · " + _format_size(_windowed_size)
		if _size_option.item_count == custom_index:
			_size_option.add_item(label, custom_index)
			_size_option.set_item_disabled(custom_index, true)
		elif _size_option.get_item_text(custom_index) != label:
			_size_option.set_item_text(custom_index, label)
		_size_option.select(custom_index)


func _refresh_available_presets() -> void:
	if _is_fullscreen() or DisplayServer.get_name() == "headless":
		return
	var work_area := DisplayServer.screen_get_usable_rect(_window.current_screen).size
	var decorations := _window.get_size_with_decorations() - _window.size
	for index in PRESET_SIZES.size():
		var framed := PRESET_SIZES[index] + decorations
		_size_option.set_item_disabled(index, framed.x > work_area.x or framed.y > work_area.y)


func _format_size(size: Vector2i) -> String:
	return "%d × %d" % [size.x, size.y]


func _load_settings() -> void:
	var settings := ConfigFile.new()
	settings.load(SETTINGS_PATH)
	_volume.set_value_no_signal(clampf(float(settings.get_value("audio", "master_volume", 100)), 0.0, 100.0))
	_apply_volume(_volume.value)
	var stored_size: Variant = settings.get_value("display", "windowed_size", _windowed_size)
	if stored_size is Vector2i:
		_windowed_size = _fit_window(stored_size)
	var fullscreen: Variant = settings.get_value("display", "fullscreen", false)
	_apply_mode(fullscreen is bool and fullscreen, _windowed_size)


func _apply_volume(value: float) -> void:
	var bus := AudioServer.get_bus_index("Master")
	AudioServer.set_bus_volume_db(bus, linear_to_db(maxf(value / 100.0, 0.0001)))
	AudioServer.set_bus_mute(bus, value <= 0)
	$Card/VolumePercent.text = "%d%%" % roundi(value)


func _change_volume(value: float) -> void:
	_apply_volume(value)
	_save_settings()


func _save_settings() -> void:
	var fullscreen := _is_fullscreen()
	var settings := ConfigFile.new()
	var result := settings.load(SETTINGS_PATH)
	if result != OK and result != ERR_FILE_NOT_FOUND:
		return
	if settings.get_value("display", "fullscreen", false) == fullscreen and \
			settings.get_value("display", "windowed_size", DEFAULT_SIZE) == _windowed_size and settings.get_value("audio", "master_volume", 100) == roundi(_volume.value):
		return
	settings.set_value("audio", "master_volume", roundi(_volume.value))
	settings.set_value("display", "fullscreen", fullscreen)
	settings.set_value("display", "windowed_size", _windowed_size)
	if settings.save(SETTINGS_PATH) != OK:
		push_warning("无法保存窗口设置")
