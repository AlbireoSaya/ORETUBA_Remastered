extends HSlider

var rest_thumb: Texture2D
var hover_thumb: Texture2D
var held_thumb: Texture2D
var rest_fill: StyleBox
var hover_fill: StyleBox
var held_fill: StyleBox


func _ready() -> void:
	drag_started.connect(_show_held)
	drag_ended.connect(_end_held)
	visibility_changed.connect(_reset_hidden)
	get_window().focus_exited.connect(_show_rest)


func _show_held() -> void:
	add_theme_icon_override("grabber", held_thumb)
	add_theme_icon_override("grabber_highlight", held_thumb)
	add_theme_stylebox_override("grabber_area", held_fill)
	add_theme_stylebox_override("grabber_area_highlight", held_fill)


func _show_rest() -> void:
	add_theme_icon_override("grabber", rest_thumb)
	add_theme_icon_override("grabber_highlight", hover_thumb)
	add_theme_stylebox_override("grabber_area", rest_fill)
	add_theme_stylebox_override("grabber_area_highlight", hover_fill)


func _end_held(_changed: bool) -> void:
	_show_rest()


func _reset_hidden() -> void:
	if not is_visible_in_tree():
		_show_rest()
