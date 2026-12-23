extends Control

signal hover_requested
signal down_requested
signal action_requested(action: String)

const ATLAS := preload("res://assets/sidebar_atlas.png")
const ACTIONS := ["日志", "流程图", "设置", "截图", "存档", "读档", "快速存档", "快速读档"]
const ROW_CENTERS := [106, 176, 246, 316, 410, 480, 550, 620]
const RIGHT_INSET := 4.0
const TRIGGER_WIDTH := 32.0
const CLOSE_DELAY := 1.5
const OPEN_DURATION := 0.28
const CLOSE_DURATION := 0.22
const NO_POINTER := Vector2(-1, -1)

# The approved PNG's rows are not equally spaced. Each state uses the same
# source rectangle within its column, so changing state leaves the label in place.
const COLUMN_LEFT := [32, 501, 969]
const SOURCE_WIDTH := 448
const SOURCE_CENTER := [94, 226, 360, 493, 615, 733, 855, 986]
const SOURCE_HALF_HEIGHT := [63, 63, 64, 61, 59, 57, 61, 63]
const ART_SCALE := 0.45
const ROW_WIDTH := roundf(SOURCE_WIDTH * ART_SCALE)
const HIDDEN_OFFSET := RIGHT_INSET + ROW_WIDTH

@onready var _panel: Control = $Rows

var _rows: Array[TextureRect] = []
var _textures: Array[Array] = []
var _close_timer: Timer
var _slide: Tween
var _target_open := false
var _pointer := NO_POINTER
var _hover_row := -1
var _armed_row := -1


func _ready() -> void:
	_close_timer = Timer.new()
	_close_timer.one_shot = true
	_close_timer.wait_time = CLOSE_DELAY
	_close_timer.timeout.connect(_slide_to.bind(false))
	add_child(_close_timer)

	for index in ACTIONS.size():
		var height := roundf(2 * SOURCE_HALF_HEIGHT[index] * ART_SCALE)
		_textures.append(_create_textures(index))
		var row := TextureRect.new()
		row.name = "Row%d" % index
		row.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		row.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		row.mouse_filter = Control.MOUSE_FILTER_STOP
		row.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		row.gui_input.connect(_on_row_input.bind(index))
		_panel.add_child(row)
		row.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
		row.offset_left = -RIGHT_INSET - ROW_WIDTH
		row.offset_right = -RIGHT_INSET
		row.offset_top = ROW_CENTERS[index] - height * 0.5
		row.offset_bottom = ROW_CENTERS[index] + height * 0.5
		_rows.append(row)
		_refresh_row(index)

	_panel.position.x = HIDDEN_OFFSET
	_panel.hide()
	get_window().mouse_exited.connect(_leave_window)
	get_window().focus_exited.connect(_leave_window)
	visibility_changed.connect(_on_visibility_changed)


func _create_textures(index: int) -> Array[AtlasTexture]:
	var textures: Array[AtlasTexture] = []
	var half_height: int = SOURCE_HALF_HEIGHT[index]
	for left: int in COLUMN_LEFT:
		var texture := AtlasTexture.new()
		texture.atlas = ATLAS
		texture.region = Rect2(left, SOURCE_CENTER[index] - half_height, SOURCE_WIDTH, half_height * 2)
		texture.filter_clip = true
		textures.append(texture)
	return textures


func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or event is not InputEventMouse:
		return

	_pointer = get_global_transform_with_canvas().affine_inverse() * event.position
	_sync_pointer()


func _sync_pointer() -> void:
	var trigger := Rect2(size.x - TRIGGER_WIDTH, 0, TRIGGER_WIDTH, size.y)
	var in_trigger := trigger.has_point(_pointer)
	var in_menu := false
	if _panel.visible:
		var first := _rows.front() as TextureRect
		var last := _rows.back() as TextureRect
		var left := _panel.position.x + first.position.x
		# The group gaps remain transparent but hold the menu open.
		var bounds := Rect2(left, first.position.y, size.x - left, last.get_rect().end.y - first.position.y)
		in_menu = bounds.has_point(_pointer)
	if in_trigger or in_menu:
		_close_timer.stop()
		_slide_to(true)
	elif _target_open and _close_timer.is_stopped():
		_close_timer.start()

	if not _panel.visible:
		return

	var hover_row := -1
	for index in _rows.size():
		var row := _rows[index]
		if row.get_rect().has_point(_pointer - _panel.position):
			hover_row = index
			break
	if _armed_row != -1 and _armed_row != hover_row:
		var previous := _armed_row
		_armed_row = -1
		_refresh_row(previous)
	_set_hover_row(hover_row)


func _on_row_input(event: InputEvent, index: int) -> void:
	if event is not InputEventMouseButton or event.button_index != MOUSE_BUTTON_LEFT:
		return
	_rows[index].accept_event()

	if event.pressed and _hover_row == index and _armed_row == -1:
		_armed_row = index
		_refresh_row(index)
		down_requested.emit()
	elif not event.pressed and _armed_row == index:
		_armed_row = -1
		_refresh_row(index)
		if _hover_row == index:
			action_requested.emit(ACTIONS[index])


func _slide_to(opened: bool) -> void:
	if _target_open == opened:
		return
	_target_open = opened
	if _slide:
		_slide.kill()
	_panel.show()

	var start := _panel.position.x
	var destination := 0.0 if opened else HIDDEN_OFFSET
	var duration := OPEN_DURATION if opened else CLOSE_DURATION
	var remaining := absf(start - destination) / HIDDEN_OFFSET
	if is_zero_approx(remaining):
		_finish_slide(opened)
		return

	_slide = create_tween().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	_slide.tween_method(_place_panel, start, destination, duration * remaining)
	_slide.finished.connect(_finish_slide.bind(opened))


func _place_panel(offset: float) -> void:
	_panel.position.x = offset
	# Reconcile a stationary pointer with the translated art and hitboxes.
	_sync_pointer()


func _finish_slide(opened: bool) -> void:
	_slide = null
	_panel.position.x = 0.0 if opened else HIDDEN_OFFSET
	if not opened:
		_panel.hide()
		_clear_pointer_state()


func _set_hover_row(index: int) -> void:
	if _hover_row == index:
		return
	var previous := _hover_row
	_hover_row = index
	_refresh_row(previous)
	_refresh_row(index)
	if index != -1:
		hover_requested.emit()


func _refresh_row(index: int) -> void:
	if index < 0:
		return
	var state := 0
	if index == _armed_row:
		state = 2
	elif index == _hover_row:
		state = 1
	_rows[index].texture = _textures[index][state]


func _clear_pointer_state() -> void:
	var previous := _armed_row
	_armed_row = -1
	_set_hover_row(-1)
	_refresh_row(previous)


func _leave_window() -> void:
	_pointer = NO_POINTER
	_sync_pointer()


func _on_visibility_changed() -> void:
	if not is_visible_in_tree():
		_pointer = NO_POINTER
		_close_timer.stop()
		_target_open = false
		if _slide:
			_slide.kill()
		_finish_slide(false)
