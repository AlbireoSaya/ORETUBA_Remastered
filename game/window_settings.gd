extends Control

signal persistence_failed

const Domain := preload("res://formal/progress_domain.gd")
const SETTINGS_PATH := Domain.PERSONAL_SETTINGS
const FORMAL_MASTER_VOLUME := 80.0
const DEFAULT_SIZE := Vector2i(1280, 960)
const PREFERRED_SIZE := Vector2i(1440, 1080)
const MINIMUM_SIZE := Vector2i(640, 480)
const WINDOWED_ITEM := 0
const FULLSCREEN_ITEM := 1
const BORDERLESS_ITEM := 2
const PRESET_SIZES: Array[Vector2i] = [
	Vector2i(800, 600),
	Vector2i(960, 720),
	Vector2i(1024, 768),
	DEFAULT_SIZE,
	PREFERRED_SIZE,
	Vector2i(1600, 1200),
]

@export var use_progress_domain := false

# The title can lose focus long before the player and its sliders exist.
# Apply the same mute policy when either scene initializes, when focus
# changes, and when the volume is edited or reloaded in the background.
class MasterVolume:
	var focused := true
	var mute_unfocused := false
	var _owns_mute := false

	func configure(settings: ConfigFile, window: Window, formal: bool) -> void:
		focused = DisplayServer.get_name() == "headless" or window.has_focus()
		mute_unfocused = formal and not is_same(settings.get_value("formal_ui", "mute_unfocused", true), false)

	func _quiet() -> bool:
		return mute_unfocused and not focused and not Engine.has_meta(&"wingless_movie_recording")

	func set_level(percent: float) -> void:
		var quiet := _quiet()
		_owns_mute = quiet and percent > 0
		var bus := AudioServer.get_bus_index("Master")
		AudioServer.set_bus_volume_db(bus, linear_to_db(maxf(percent / 100.0, 0.0001)))
		AudioServer.set_bus_mute(bus, quiet or percent <= 0)

	func focus_changed(active: bool) -> bool:
		focused = active
		var quiet := _quiet()
		var bus := AudioServer.get_bus_index("Master")
		if quiet and not AudioServer.is_bus_mute(bus):
			_owns_mute = true
			AudioServer.set_bus_mute(bus, true)
		elif not quiet and _owns_mute:
			_owns_mute = false
			AudioServer.set_bus_mute(bus, false)
		return quiet


var master_audio := MasterVolume.new()

@onready var _window: Window = get_window()
@onready var _mode_option: OptionButton = $Card/WindowMode
@onready var _size_option: OptionButton = $Card/WindowSize
@onready var _close_button: Button = $Card/Close

@onready var _volume: HSlider = $Card/MasterVolume
var _pending_resize := Vector2i.ZERO
var _resize_age := 0.0
var _windowed_size := DEFAULT_SIZE
var _startup_windowed_size := Vector2i.ZERO
var _applying_mode := false


func _ready() -> void:
	_mode_option.add_item("窗口化", WINDOWED_ITEM)
	_mode_option.add_item("全屏", FULLSCREEN_ITEM)
	_mode_option.add_item("无边框", BORDERLESS_ITEM)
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
	return OS.has_feature("mobile") or _window.mode in [Window.MODE_FULLSCREEN, Window.MODE_EXCLUSIVE_FULLSCREEN]


static func _fit_window(window: Window, requested: Vector2i, _use_height := false) -> Vector2i:
	var fitted := requested.max(MINIMUM_SIZE)
	if DisplayServer.get_name() != "headless":
		var area := DisplayServer.screen_get_usable_rect(window.current_screen).size
		var frame := (window.get_size_with_decorations() - window.size).max(Vector2i.ZERO)
		fitted = fitted.min((area - frame).max(MINIMUM_SIZE))
	return fitted


func _on_visibility_changed() -> void:
	if is_visible_in_tree():
		_refresh_controls()
		_refresh_available_presets()


func _process(delta: float) -> void:
	if OS.has_feature("mobile") or _applying_mode or _window.mode != Window.MODE_WINDOWED:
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
	_apply_mode(false, _fit_window(_window, actual, change.y * 4 > change.x * 3))
	_save_settings(true)


func _on_window_size_changed() -> void:
	if not _applying_mode and is_visible_in_tree():
		_refresh_controls()


func mode_name() -> String:
	return "全屏" if _is_fullscreen() else "无边框" if _window.borderless else "窗口"


func _select_mode(index: int) -> void:
	if OS.has_feature("mobile"):
		return
	_window.borderless = index == BORDERLESS_ITEM
	_apply_mode(index == FULLSCREEN_ITEM, _windowed_size)
	_save_settings(true)


func _select_size(index: int) -> void:
	if not _is_fullscreen() and index >= 0 and index < PRESET_SIZES.size():
		_apply_mode(false, PRESET_SIZES[index])
		_save_settings(true)


func _apply_mode(fullscreen: bool, windowed_size: Vector2i) -> void:
	# Windows can report intermediate sizes while switching window styles.
	_applying_mode = true
	_windowed_size = _apply_window_mode(_window, fullscreen, windowed_size)
	_applying_mode = false
	_on_window_size_changed()
	_refresh_available_presets()


static func _apply_window_mode(window: Window, fullscreen: bool, windowed_size: Vector2i) -> Vector2i:
	if window.content_scale_size != DEFAULT_SIZE:
		window.content_scale_size = DEFAULT_SIZE
	if OS.has_feature("mobile"):
		return DEFAULT_SIZE
	var mode := Window.MODE_FULLSCREEN if fullscreen else Window.MODE_WINDOWED
	if window.mode != mode:
		window.mode = mode
	if fullscreen:
		return windowed_size
	var fitted := _fit_window(window, windowed_size)
	if window.size != fitted:
		window.size = fitted
	if DisplayServer.get_name() != "headless":
		var area := DisplayServer.screen_get_usable_rect(window.current_screen)
		var frame_position := window.get_position_with_decorations()
		var end := area.end - window.get_size_with_decorations()
		var position := frame_position.clamp(area.position, end.max(area.position)) + window.position - frame_position
		if window.position != position:
			window.position = position
	return fitted


static func apply_startup_window(window: Window, settings: ConfigFile) -> Vector2i:
	if OS.has_feature("mobile"):
		window.content_scale_size = DEFAULT_SIZE
		return DEFAULT_SIZE
	if Engine.has_meta(&"wingless_movie_recording"):
		window.mode = Window.MODE_WINDOWED
		window.borderless = true
		window.content_scale_size = DEFAULT_SIZE
		window.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
		window.size = PREFERRED_SIZE
		return PREFERRED_SIZE
	if window.min_size != MINIMUM_SIZE:
		window.min_size = MINIMUM_SIZE
	var borderless: Variant = settings.get_value("display","borderless",false)
	window.borderless = borderless is bool and borderless
	var stored_size: Variant = settings.get_value("display", "windowed_size", DEFAULT_SIZE)
	var windowed_size := _fit_window(window, stored_size) if stored_size is Vector2i else DEFAULT_SIZE
	var fullscreen: Variant = settings.get_value("display", "fullscreen", false)
	if not settings.has_section("display") and DisplayServer.get_name() != "headless":
		# Use the full screen when the 4:3 client plus its frame will not fit.
		if _fit_window(window, PREFERRED_SIZE) == PREFERRED_SIZE:
			windowed_size = PREFERRED_SIZE
		else:
			fullscreen = true
	return _apply_window_mode(window, fullscreen is bool and fullscreen, windowed_size)


func _refresh_controls() -> void:
	var fullscreen := _is_fullscreen()
	_mode_option.disabled = OS.has_feature("mobile")
	_mode_option.select(FULLSCREEN_ITEM if fullscreen else BORDERLESS_ITEM if _window.borderless else WINDOWED_ITEM)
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


func adopt_startup_window(windowed_size: Vector2i) -> void:
	# The title already applied the settings. Keep live geometry and let the
	# normal resize handling settle and save any adjustment made since then.
	_startup_windowed_size = windowed_size


func reload_progress_domain() -> void:
	# A new domain has no display preference yet. Retain live geometry on
	# that first switch, then let each domain own its persisted preferences.
	var cfg := ConfigFile.new()
	var status := cfg.load(_settings_file())
	var inherit_display := status == ERR_FILE_NOT_FOUND or (status == OK and not cfg.has_section("display"))
	_startup_windowed_size = (_window.size if _window.mode == Window.MODE_WINDOWED else _windowed_size) if inherit_display else Vector2i.ZERO
	_pending_resize = Vector2i.ZERO
	_resize_age = 0.0
	_load_settings()
	if inherit_display:
		_save_settings(true)
	_refresh_controls()
	_refresh_available_presets()


func _settings_file() -> String:
	return Domain.settings_path() if use_progress_domain else SETTINGS_PATH


func _default_volume() -> float:
	return FORMAL_MASTER_VOLUME if use_progress_domain else 100.0


func _load_settings() -> void:
	var settings := ConfigFile.new()
	settings.load(_settings_file())
	master_audio.configure(settings, _window, use_progress_domain)
	_volume.set_value_no_signal(read_master_volume(settings, _default_volume()))
	_apply_volume(_volume.value)
	if _startup_windowed_size == Vector2i.ZERO:
		_windowed_size = apply_startup_window(_window, settings)
	else:
		_windowed_size = _startup_windowed_size


static func read_master_volume(settings: ConfigFile, fallback := 100.0) -> float:
	var saved: Variant = settings.get_value("audio", "master_volume", fallback)
	# Older hand-edited files may store a percentage as a numeric string.
	if saved is String and saved.is_valid_float():
		saved = saved.to_float()
	if not (saved is int or saved is float) or not is_finite(float(saved)):
		return fallback
	return roundf(clampf(float(saved), 0.0, 100.0))


static func apply_master_volume(value: float) -> void:
	MasterVolume.new().set_level(value)


func _apply_volume(value: float) -> void:
	master_audio.set_level(value)
	$Card/VolumePercent.text = "%d%%" % roundi(value)


func _change_volume(value: float) -> void:
	_apply_volume(value)
	_save_settings()


func _save_settings(explicit_display_change := false) -> void:
	var fullscreen := _is_fullscreen()
	var settings := ConfigFile.new()
	var path := _settings_file()
	if path.is_empty():
		persistence_failed.emit()
		return
	var result := settings.load(path)
	if result != OK and result != ERR_FILE_NOT_FOUND:
		persistence_failed.emit()
		return
	var saved: Variant = settings.get_value("audio", "master_volume", _default_volume())
	var same_volume: bool = (saved is int or saved is float) and saved == roundi(_volume.value)
	if not settings.has_section("display"):
		# Closing without adjusting a setting must not preempt legacy progress import.
		if not explicit_display_change and same_volume:
			return
	elif same_volume and is_same(settings.get_value("display", "borderless", false), _window.borderless) \
			and is_same(settings.get_value("display", "fullscreen", false), fullscreen) \
			and is_same(settings.get_value("display", "windowed_size", DEFAULT_SIZE), _windowed_size):
		return
	settings.set_value("audio", "master_volume", roundi(_volume.value))
	settings.set_value("display", "fullscreen", fullscreen)
	settings.set_value("display","borderless",_window.borderless)
	settings.set_value("display", "windowed_size", _windowed_size)
	if not preload("res://system/persist.gd").commit(settings, path):
		persistence_failed.emit()
		push_warning("无法保存窗口设置")
