extends Control

## 初晴 r46. The director owns H, visibility, overlays and action routing.
signal activated(index: int)
signal focus_changed(index: int)

const LABELS := ["开始游戏", "继续游戏", "读取存档", "流程图", "鉴赏模式", "系统设置", "退出游戏"]
const ORIGIN := Vector2(1165, 562)
const BUTTON_SIZE := Vector2(275, 66)
const PITCH := 67.0
const TRANSITION := 0.100
const MOUSE := -1
const GLYPHS := preload("res://menu/glyphs.png")
const SPARK := preload("res://menu/spark.png")
const RULE := preload("res://menu/rule.png")
const ORIGINAL := preload("res://menu/original.png")
const QUEST := preload("res://menu/quest.png")
const ORIGINAL_GLOW := preload("res://menu/original_glow.png")
const QUEST_GLOW := preload("res://menu/quest_glow.png")
const PAINT := preload("res://menu/chuhare.gdshader")
const Layout := preload("res://menu/layout.gd")

var selected_index := 0
var _scene_index := 1
var _origin := ORIGIN
var _show_brand := true
var _show_menu := true
var _inspecting := false
var _enabled := true
var _keyboard := false
var _pointer := -1
var _held_by := 0
var _finish_press := false
var _press := 0.0
var _hover: Array[float] = []
var _rows: Array[Control] = []
var _text: Array[Sprite2D] = []
var _stars: Array[Sprite2D] = []


func setup() -> void:
	size = Vector2(1440, 1080)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	for i in LABELS.size():
		var row := Control.new()
		row.name = "Choice%d" % i
		row.accessibility_name = LABELS[i]
		row.position = ORIGIN + Vector2(0, PITCH * i)
		row.size = BUTTON_SIZE
		row.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		row.mouse_entered.connect(_pointer_in.bind(i))
		row.mouse_exited.connect(_pointer_out.bind(i))
		row.focus_entered.connect(_focus_in.bind(i))
		row.gui_input.connect(_on_input.bind(i))
		add_child(row)
		_rows.append(row)
		var atlas := AtlasTexture.new()
		atlas.atlas = GLYPHS
		atlas.region = Rect2(Vector2(0, BUTTON_SIZE.y * i), BUTTON_SIZE)
		var face := _image(row, atlas)
		var paint := ShaderMaterial.new()
		paint.shader = PAINT
		face.material = paint
		_text.append(face)
		_stars.append(_image(row, SPARK))
		_hover.append(1.0 if i == selected_index else 0.0)
		_paint(i)
	_layout()
	set_enabled(_enabled)
	focus_changed.emit(selected_index)


func _image(parent: Control, asset: Texture2D) -> Sprite2D:
	# Keep the hit area fixed. Control pixels snap to integers, but the r46
	# artwork moves continuously by 0..1.5 px inside the hit area.
	var item := Sprite2D.new()
	item.centered = false
	item.texture = asset
	parent.add_child(item)
	return item


func set_summer(value: bool) -> void:
	set_scene_index(0 if value else 1)


func set_scene_index(index: int) -> void:
	if index == _scene_index or index < 0 or index >= Layout.BRAND.size():
		return
	_cancel()
	_scene_index = index
	_layout()


func set_inspecting(open: bool) -> void:
	if open == _inspecting:
		return
	_inspecting = open
	_layout()


func _layout() -> void:
	var left := _scene_index in Layout.LEFT_MENU
	var anchor := ORIGIN.x - float(Layout.INSET.get(_scene_index, 0.0))
	var menu_pos := Vector2(0 if left else anchor, 590 if _scene_index in Layout.LOW_MENU else ORIGIN.y)
	if _origin != menu_pos:
		_pointer = -1
	_origin = menu_pos
	var panel_right := Layout.panel_right(_scene_index)
	_show_menu = not _inspecting or left == panel_right
	_show_brand = not _inspecting or (Layout.BRAND[_scene_index].x > 720.0) != panel_right
	for i in _rows.size():
		_rows[i].position = _origin + Vector2(0, PITCH * i)
		_rows[i].visible = _show_menu
	queue_redraw()


func set_enabled(value: bool) -> void:
	_enabled = value
	if not value:
		_pointer = -1
		# An action may open a panel before the key is physically released.
		if _held_by == KEY_ENTER or _held_by == KEY_KP_ENTER:
			_release()
		elif _held_by != 0:
			_cancel()
	for row in _rows:
		row.mouse_filter = Control.MOUSE_FILTER_STOP if value else Control.MOUSE_FILTER_IGNORE
		row.focus_mode = Control.FOCUS_ALL if value else Control.FOCUS_NONE
	if value and not _rows.is_empty() and _rows[selected_index].is_visible_in_tree():
		_rows[selected_index].grab_focus()
	queue_redraw()


func is_continue_hovered() -> bool:
	return _enabled and is_visible_in_tree() and selected_index == 1 and _pointer == 1


func apply_frame(p: Dictionary) -> void:
	var dt := float(p.get("ui_dt", p.get("dt", 0.0)))
	if dt <= 0.0 or not is_visible_in_tree():
		return
	var step := dt / TRANSITION
	var last_press := _press
	_press = _advance(_press, _held_by != 0 or _finish_press, step)
	# A short click still reaches full blue for a frame, then eases back over 100 ms.
	if _press >= 1.0:
		_finish_press = false
	for i in _rows.size():
		var previous := _hover[i]
		_hover[i] = _advance(previous, i == selected_index, step)
		if previous != _hover[i] or (i == selected_index and last_press != _press):
			_paint(i)


func _advance(previous: float, rising: bool, step: float) -> float:
	# Avoid an extra frame of blue when the last step ends a fraction below 1.
	var goal := 1.0 if rising else 0.0
	var next := move_toward(previous, goal, step)
	return goal if is_equal_approx(next, goal) else next


func _paint(i: int) -> void:
	var down := _press if i == selected_index else 0.0
	var shift := Vector2(0.0, 1.5 * down)
	var paint := _text[i].material as ShaderMaterial
	paint.set_shader_parameter("state", Vector2(_hover[i], down))
	_text[i].position = shift
	_stars[i].position = Vector2(238, 16) + shift
	_stars[i].self_modulate.a = _hover[i] * (1.0 - 0.63 * down)


func _cancel() -> void:
	_held_by = 0
	_finish_press = false
	_press = 0.0
	if not _rows.is_empty():
		_paint(selected_index)


func _release() -> void:
	_held_by = 0
	_finish_press = _press < 1.0


func _select(index: int, keyboard: bool) -> void:
	if _keyboard != keyboard:
		_keyboard = keyboard
		queue_redraw()
	if selected_index == index:
		return
	_cancel()
	selected_index = index
	_rows[index].grab_focus()
	queue_redraw()
	focus_changed.emit(index)


func _pointer_in(i: int) -> void:
	if _enabled:
		_pointer = i
		_select(i, false)


func _pointer_out(i: int) -> void:
	if _pointer == i:
		_pointer = -1


func _focus_in(i: int) -> void:
	if _enabled and i != selected_index:
		_select(i, _pointer != i)


func _on_input(event: InputEvent, i: int) -> void:
	if not _enabled or not is_visible_in_tree():
		return
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		_rows[i].accept_event()
		if event.pressed:
			_pointer = i
			_select(i, false)
			_held_by = MOUSE
		elif _held_by == MOUSE:
			if not event.canceled and i == selected_index and Rect2(Vector2.ZERO, BUTTON_SIZE).has_point(event.position):
				_release()
				activated.emit(i)
			else:
				_cancel()
	elif event is InputEventKey:
		_on_key(event)


func _on_key(event: InputEventKey) -> void:
	var code := event.keycode if event.keycode != KEY_NONE else event.physical_keycode
	if not event.pressed:
		if _held_by == code and code != 0:
			_rows[selected_index].accept_event()
			_release()
			if code == KEY_SPACE:
				activated.emit(selected_index)
		return
	if event.alt_pressed or event.ctrl_pressed or event.meta_pressed:
		return
	if code == KEY_UP or code == KEY_DOWN:
		_rows[selected_index].accept_event()
		var direction := 1 if code == KEY_DOWN else -1
		_select(posmod(selected_index + direction, LABELS.size()), true)
	elif code == KEY_ENTER or code == KEY_KP_ENTER or code == KEY_SPACE:
		_rows[selected_index].accept_event()
		if not event.echo:
			_select(selected_index, true)
			_held_by = code
			if code != KEY_SPACE:
				activated.emit(selected_index)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_WINDOW_FOCUS_OUT or (what == NOTIFICATION_VISIBILITY_CHANGED and not is_visible_in_tree()):
		_pointer = -1
		_cancel()


func _draw() -> void:
	if _show_brand:
		var brand: Vector3 = Layout.BRAND[_scene_index]
		var start := Vector2(brand.x, brand.y)
		var factor := brand.z
		_logo(ORIGINAL, ORIGINAL_GLOW, start, factor)
		if _scene_index in Layout.STACKED:
			_separator(start + (Vector2(55, 127) * factor).round(), Vector2(roundf(216 * factor), 0))
			_logo(QUEST, QUEST_GLOW, start + Vector2(-1, 140) * factor, factor)
		else:
			_separator(start + (Vector2(347, 3) * factor).round(), Vector2(0, roundf(108 * factor)))
			_logo(QUEST, QUEST_GLOW, start + Vector2(327, 0) * factor, factor)
	if not _show_menu:
		return
	# Only mirror the horizontal rules. The original glyphs and sparkle stay upright.
	var left := _origin.x == 0.0
	var offset := Vector2(size.x if left else _origin.x - ORIGIN.x, _origin.y - ORIGIN.y)
	draw_set_transform(offset, 0.0, Vector2(-1 if left else 1, 1))
	if _scene_index in Layout.SHORT_RULE:
		draw_texture_rect(RULE, Rect2(1180, 549, 260, 9), false)
		draw_texture_rect(RULE, Rect2(1180, 1024, 260, 9), false)
	else:
		draw_texture(RULE, Vector2(1038, 549))
		draw_texture(RULE, Vector2(1038, 1024))
	draw_set_transform(Vector2.ZERO)
	if _enabled and _keyboard:
		var mark := _origin + Vector2(202, 60 + PITCH * selected_index)
		draw_rect(Rect2(mark + Vector2.DOWN, Vector2(32, 1)), Color("19375aab"))
		draw_rect(Rect2(mark, Vector2(32, 1)), Color("fffaf2"))


func _logo(logo: Texture2D, glow: Texture2D, pos: Vector2, factor: float) -> void:
	draw_texture_rect(glow, Rect2(pos - Vector2(20, 20) * factor, glow.get_size() * factor), false)
	draw_texture_rect(logo, Rect2(pos, (glow.get_size() - Vector2(40, 40)) * factor), false)


func _separator(start: Vector2, span: Vector2) -> void:
	var axis := Vector2.DOWN if span.x == 0.0 else Vector2.RIGHT
	for n in int(span.length()):
		var t := (n + 0.5) / span.length()
		var tint := Color("89acc9").lerp(Color("85accb"), clampf((t - 0.23) / 0.55, 0.0, 1.0))
		tint.a = minf(1.0, minf(t / 0.23, (1.0 - t) / 0.22))
		draw_rect(Rect2(start + axis * n, Vector2.ONE), tint)
