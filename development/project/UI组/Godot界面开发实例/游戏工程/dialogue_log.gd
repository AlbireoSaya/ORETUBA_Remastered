extends Control

signal rollback_requested(route: String, line_index: int, portrait_key: String)

const SCROLL_STEP := 76.0

@onready var close_button: Button = $Card/Close
@onready var scroll: ScrollContainer = $Card/Scroll
@onready var entries: VBoxContainer = $Card/Scroll/Entries
@onready var _confirmation: Control = $Confirm
@onready var _decline: Button = $Confirm/Card/No

var _snap_generation := 0
var _pending_location: Dictionary
var _jump_before_confirmation: Button
var _scroll_before_confirmation := 0.0


func _ready() -> void:
	$Confirm/Card/Yes.pressed.connect(_confirm_jump)
	_decline.pressed.connect(cancel_confirmation)


func append_line(character: String, text: String, route: String, line_index: int, portrait_key: String) -> void:
	var entry := VBoxContainer.new()
	entry.name = "Entry%d" % entries.get_child_count()
	entry.add_theme_constant_override("separation", 7)

	var row := HBoxContainer.new()
	row.name = "Row"
	row.add_theme_constant_override("separation", 18)
	entry.add_child(row)

	var jump_button := Button.new()
	jump_button.name = "Jump"
	jump_button.text = "跳转"
	jump_button.custom_minimum_size = Vector2(88, 42)
	jump_button.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	jump_button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	jump_button.add_theme_font_size_override("font_size", 18)
	jump_button.pressed.connect(_ask_jump.bind(jump_button, route, line_index, portrait_key))
	jump_button.focus_entered.connect(_show_focused_jump.bind(jump_button))
	row.add_child(jump_button)

	var copy := VBoxContainer.new()
	copy.name = "Copy"
	copy.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	copy.add_theme_constant_override("separation", 4)
	row.add_child(copy)

	var speaker := Label.new()
	speaker.name = "Speaker"
	speaker.text = character if not character.is_empty() else "旁白"
	speaker.add_theme_font_size_override("font_size", 17)
	speaker.add_theme_color_override("font_color", Color(1.0, 0.8, 0.61))
	copy.add_child(speaker)

	var line := Label.new()
	line.name = "Text"
	line.text = text
	line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	line.add_theme_font_size_override("font_size", 22)
	copy.add_child(line)

	var separator := HSeparator.new()
	separator.modulate.a = 0.28
	entry.add_child(separator)
	entries.add_child(entry)


func has_jump_focus() -> bool:
	var focused := get_viewport().gui_get_focus_owner()
	return focused is Button and entries.is_ancestor_of(focused)


func _show_focused_jump(button: Button) -> void:
	# A clicked button is already at least partly visible. Keep the original scroll there.
	if not scroll.get_global_rect().intersects(button.get_global_rect()):
		scroll.ensure_control_visible(button)


func _ask_jump(button: Button, route: String, line_index: int, portrait_key: String) -> void:
	if confirm_open():
		return
	_snap_generation += 1
	_scroll_before_confirmation = scroll.get_v_scroll_bar().value
	_jump_before_confirmation = button
	_pending_location = {"route": route, "line_index": line_index, "portrait_key": portrait_key}
	_confirmation.show()
	_decline.grab_focus()


func confirm_open() -> bool:
	return _confirmation.visible


func cancel_confirmation() -> void:
	if not confirm_open():
		return
	_confirmation.hide()
	if is_instance_valid(_jump_before_confirmation) and _jump_before_confirmation.is_visible_in_tree():
		_jump_before_confirmation.grab_focus()
	scroll.get_v_scroll_bar().value = _scroll_before_confirmation
	_jump_before_confirmation = null
	_pending_location = {}


func _confirm_jump() -> void:
	if not confirm_open():
		return
	var location := _pending_location
	cancel_confirmation()
	rollback_requested.emit(location["route"], location["line_index"], location["portrait_key"])


func clear() -> void:
	cancel_confirmation()
	for entry in entries.get_children():
		entries.remove_child(entry)
		entry.queue_free()


func open_at_latest() -> void:
	cancel_confirmation()
	show()
	close_button.grab_focus()
	_scroll_to_latest()

	# The list may have grown while hidden. Let the Containers lay out before snapping again.
	_snap_generation += 1
	var generation := _snap_generation
	await get_tree().process_frame
	if visible and generation == _snap_generation:
		_scroll_to_latest()


func at_latest() -> bool:
	var bar := scroll.get_v_scroll_bar()
	return bar.value >= bar.max_value - bar.page - 1.0


func scroll_by(steps: float) -> void:
	_snap_generation += 1
	var bar := scroll.get_v_scroll_bar()
	bar.value += steps * SCROLL_STEP


func jump(to_latest: bool) -> void:
	_snap_generation += 1
	var bar := scroll.get_v_scroll_bar()
	bar.value = bar.max_value if to_latest else bar.min_value


func _scroll_to_latest() -> void:
	var bar := scroll.get_v_scroll_bar()
	bar.value = bar.max_value
