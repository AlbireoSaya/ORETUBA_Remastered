extends Control

signal closed
signal hover_requested
signal down_requested

const SystemButton = preload("res://system/system_button.gd")
const LOCK_MARK = preload("res://flowchart/art/nodes/textures/marker_lock.png")
const ROUTE_ART := {
	"asuka": preload("res://flowchart/art/routes/asuka.png"),
	"kyo": preload("res://flowchart/art/routes/kyo.png"),
	"hiyoko": preload("res://flowchart/art/routes/hiyoko.png"),
	"naru": preload("res://flowchart/art/routes/naru.png"),
	"ai": preload("res://flowchart/art/routes/ai.png"),
	"kobato": preload("res://flowchart/art/routes/kobato.png"),
	"misaki": preload("res://flowchart/art/routes/misaki.png"),
}
const ROUTE_NAMES := {
	"asuka": "渡来明日香", "kyo": "山科京", "hiyoko": "玉泉日和子",
	"naru": "凤鸣", "ai": "香田亚衣", "kobato": "羽田小鸠", "misaki": "林田美咲",
}
const SAMPLE_IDS := ["bg14", "bg44", "bg24", "bg63", "bg05", "bg31", "bg01", "bg13", "bg15", "bg20", "bg30", "bg34"]
## A blank card demonstrates how a locked slot looks. These are not saved progress entries.
const ALBUM_SLOTS := [0, 1, -1, 2, 3, 4, -1, 5, -1, 6, 7, 8, 9, 10, 11]
const PAGE_SIZE := 9
const ALBUM_HINT := "试玩样片　·　滚轮翻页　·　点击查看大图"
const SOURCE_LIBRARY := "../../../资源组/游戏资源库/美术/现行/背景/2026-11-27-1022"
const SOURCE_FILES := {
	"bg14": "bg14__background-c76b57514d09d20f_1.png",
	"bg44": "bg44__background-39a4c7cde00ba18e_1.png",
	"bg24": "bg24__background-aeb8d19d4ece126c_1.png",
	"bg63": "bg63__background-1dad9c275c65ac91_1.png",
	"bg05": "bg05__background-22d24d15625bc53d_1.png",
	"bg31": "bg31__background-16886ba4f661fc78_1.png",
	"bg01": "BG01__background-ba23e867b71c5d54_1.png",
	"bg13": "bg13__background-6aabb725f41347dc_1.png",
	"bg15": "bg15__background-2fc766901afe620c_1.png",
	"bg20": "bg20__background-7fefea61c00d4cc7_1.png",
	"bg30": "bg30__background-f3e77abed4bb5da4_1.png",
	"bg34": "bg34__background-e441c3d84832f914_1.png",
}
const INK := Color("#1c304a")
const RED := Color("#a64131")
const PAPER := Color("#f8f0e1")
const OUTER := Color("#e6dbcb")
const LINE := Color("#b1a48e")
const BUTTON := Color("#fbf3e3")
const MUTED := Color("#716455")
const FOOTER := Color("#f1e6d4")

var _album: Control
var _viewer: Control
var _tiles: Array[Button] = []
var _photos: Array[TextureRect] = []
var _lock_marks: Array[Control] = []
var _expand_marks: Array[Control] = []
var _filters: Dictionary = {}
var _outlines: Dictionary = {}
var _status: Label
var _empty: Label
var _prev_page: Button
var _next_page: Button
var _page_count: Label
var _back: Button
var _photo_port: Control
var _artwork: TextureRect
var _focus_before_viewer: Button
var _pan_pixels := Vector2.ZERO
var _port_pixels := Vector2.ZERO
var _dragging := false
var _drag_origin := Vector2.ZERO
var _drag_mouse_origin := Vector2.ZERO
var _regular := SystemFont.new()
var _bold := SystemFont.new()
var _filter := "all"
var _page := 0
var _slots: Array[int] = []
var _page_sample: Array[int] = []
var _press_sample: Dictionary = {}


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	mouse_force_pass_scroll_events = false
	_regular.font_names = PackedStringArray(["Microsoft YaHei", "Microsoft YaHei UI", "Noto Sans CJK SC", "SimHei"])
	_bold.font_names = _regular.font_names
	_bold.font_weight = 700
	_build_album()
	_build_viewer()
	get_window().size_changed.connect(_resize_viewer)
	get_window().focus_exited.connect(_cancel_drag)
	hide()


func is_open() -> bool:
	return is_visible_in_tree()


func open_gallery() -> void:
	if is_open():
		return
	_album.show()
	_viewer.hide()
	_select_filter("all")
	show()
	_filters["all"].grab_focus()


func close() -> void:
	if not is_open():
		return
	_end_viewer()
	_press_sample.clear()
	for photo in _photos:
		photo.texture = null
	_page_sample.clear()
	var focus := get_viewport().gui_get_focus_owner()
	if focus != null and is_ancestor_of(focus):
		focus.release_focus()
	hide()


func cancel() -> void:
	if not is_open():
		return
	if _viewer.visible:
		_return_to_album()
	else:
		close()
		closed.emit()


func _gui_input(event: InputEvent) -> void:
	if not is_open() or not event is InputEventMouseButton:
		return
	if event.button_index not in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
		return
	if event.pressed:
		var step := -1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1
		if not _viewer.visible:
			_step_page(step)
	accept_event()


func _build_album() -> void:
	_album = _layer("Album")
	_patch(_album, Rect2(1013, 26, 241, 804), Color("#f0e5d3"))
	_patch(_album, Rect2(1012, 25, 1, 806), Color("#cabc9f"))
	_patch(_album, Rect2(49, 116, 1184, 1), Color("#b5a88e"))
	_patch(_album, Rect2(54, 58, 4, 36), RED)
	_label(_album, "Title", "CG鉴赏", Rect2(72, 46, 245, 58), 39, true)
	_label(_album, "FilterHeading", "筛选", Rect2(1032, 55, 203, 40), 25, true)
	_status = _label(_album, "Hint", ALBUM_HINT, Rect2(470, 57, 497, 45), 16)
	_status.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_status.add_theme_color_override("font_color", MUTED)

	var grid := _group(_album, "Images", Rect2(63, 136, 908, 680))
	for i in PAGE_SIZE:
		var offset := Vector2(float(i % 3) * 310.0, floorf(float(i) / 3.0) * 232.0)
		var tile := _make_button(grid, "Slot%d" % (i + 1), "", Rect2(offset, Vector2(288, 216)), true)
		tile.normal_skin = _flat(Color("#fff8e9"), LINE)
		tile.selected_skin = tile.normal_skin
		tile.held_skin = _flat(Color("#f5decc"), RED, 2)
		tile.add_theme_stylebox_override("normal", tile.normal_skin)
		tile.add_theme_stylebox_override("pressed", tile.selected_skin)
		tile.add_theme_stylebox_override("hover", _flat(Color("#fff8e9"), RED, 2))
		tile.add_theme_stylebox_override("disabled", _flat(Color("#fff8e9"), LINE))
		tile.pressed.connect(_open_tile.bind(i))
		tile.button_down.connect(_arm_tile.bind(i))
		var photo := _picture(tile, "Thumbnail", Rect2(8, 6, 272, 204))
		photo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		var locked := _group(tile, "Locked", Rect2(8, 6, 272, 204))
		_panel(locked, Rect2(Vector2.ZERO, locked.size), _flat(Color("#ece1cf"), Color("#d0c2ac"), 1, 0))
		var lock_texture := _picture(locked, "Lock", Rect2(119, 64, 34, 34))
		lock_texture.texture = LOCK_MARK
		lock_texture.modulate = Color("#958e83")
		var lock_text := _label(locked, "Status", "未解锁", Rect2(0, 107, 272, 31), 17)
		lock_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		lock_text.add_theme_color_override("font_color", MUTED)
		var expand := _group(tile, "OpenImage", Rect2(239, 169, 34, 34))
		_panel(expand, Rect2(Vector2.ZERO, expand.size), _flat(RED, RED))
		var arrow := _label(expand, "Arrow", "↗", Rect2(Vector2.ZERO, expand.size), 21)
		arrow.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		arrow.add_theme_color_override("font_color", Color("#fff8e9"))
		expand.hide()
		tile.mouse_entered.connect(func() -> void: expand.visible = not tile.disabled)
		tile.mouse_exited.connect(expand.hide)
		_tiles.append(tile)
		_photos.append(photo)
		_lock_marks.append(locked)
		_expand_marks.append(expand)

	_empty = _label(_album, "Empty", "该角色暂无试玩样片", Rect2(63, 387, 908, 55), 25)
	_empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_empty.add_theme_color_override("font_color", MUTED)

	var filter_list := _group(_album, "Filters", Rect2(1031, 143, 210, 571))
	var ids := ["all", "background", "asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]
	for row in ids.size():
		var id: String = ids[row]
		var art: Texture2D = ROUTE_ART.get(id)
		var caption := "全部" if id == "all" else "背景/其他素材" if id == "background" else ""
		var button := _make_button(filter_list, "Filter_" + id, caption, Rect2(0, row * 65, 210, 51), true)
		button.toggle_mode = true
		button.pressed.connect(_select_filter.bind(id))
		if art:
			button.tooltip_text = ROUTE_NAMES[id]
			button.texture_filter = TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			button.normal_skin = _image_box(art, Color.WHITE)
			button.selected_skin = button.normal_skin
			button.held_skin = _image_box(art, Color("#beaba3"))
			button.add_theme_stylebox_override("normal", button.normal_skin)
			button.add_theme_stylebox_override("pressed", button.selected_skin)
			button.add_theme_stylebox_override("hover", _image_box(art, Color("#f5ddcb")))
			var outline := _panel(button, Rect2(0, 0, 210, 51), _flat(Color.TRANSPARENT, RED, 2))
			_outlines[id] = outline
		else:
			button.alignment = HORIZONTAL_ALIGNMENT_LEFT
			button.normal_skin.content_margin_left = 24.0
			button.held_skin.content_margin_left = 24.0
			button.selected_skin.content_margin_left = 24.0
			button.get_theme_stylebox("hover").content_margin_left = 24.0
			_patch(button, Rect2(9, 10, 3, 31), Color("#49627d"))
			_outlines[id] = _patch(button, Rect2(9, 10, 3, 31), RED)
		_filters[id] = button

	_patch(_album, Rect2(26, 831, 1228, 103), FOOTER)
	_patch(_album, Rect2(24, 831, 1232, 1), LINE)
	_back = _make_button(_album, "ReturnButton", "‹ 返回", Rect2(55, 858, 119, 45))
	_back.pressed.connect(cancel)
	_prev_page = _make_button(_album, "PreviousPage", "‹  上一页", Rect2(370, 858, 105, 45), true)
	_next_page = _make_button(_album, "NextPage", "下一页  ›", Rect2(558, 858, 106, 45), true)
	_prev_page.pressed.connect(_step_page.bind(-1))
	_next_page.pressed.connect(_step_page.bind(1))
	_panel(_album, Rect2(475, 858, 83, 45), _flat(BUTTON, LINE, 1, 0))
	_page_count = _label(_album, "PageCount", "", Rect2(475, 858, 83, 45), 20)
	_page_count.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER


func _build_viewer() -> void:
	_viewer = Control.new()
	_viewer.name = "Viewer"
	add_child(_viewer)
	_viewer.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_viewer.mouse_filter = MOUSE_FILTER_STOP
	_viewer.mouse_force_pass_scroll_events = false
	_viewer.focus_mode = FOCUS_ALL
	var curtain := _patch(_viewer, Rect2(), Color(0.063, 0.094, 0.133, 0.57))
	curtain.name = "Dimmer"
	curtain.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_photo_port = _group(_viewer, "PhotoPort", Rect2())
	_photo_port.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_photo_port.mouse_filter = MOUSE_FILTER_STOP
	_photo_port.clip_contents = true
	_photo_port.gui_input.connect(_drag_photo)
	_photo_port.resized.connect(_resize_viewer)
	_artwork = _picture(_photo_port, "Artwork", Rect2())
	_artwork.texture_filter = TEXTURE_FILTER_NEAREST
	_artwork.stretch_mode = TextureRect.STRETCH_SCALE
	_viewer.hide()

func _select_filter(id: String) -> void:
	if id != _filter or _slots.is_empty():
		_filter = id
		_page = 0
		_slots.clear()
		if id == "all":
			_slots.assign(ALBUM_SLOTS)
		elif id == "background":
			_slots.assign(range(SAMPLE_IDS.size()))
	for filter_id in _filters:
		_filters[filter_id].set_pressed_no_signal(filter_id == _filter)
		_outlines[filter_id].visible = filter_id == _filter
	_refresh_album()


func _step_page(delta: int) -> void:
	var target := clampi(_page + delta, 0, _last_page())
	if target == _page:
		return
	_page = target
	_refresh_album()


func _last_page() -> int:
	return maxi(0, ceili(float(_slots.size()) / PAGE_SIZE) - 1)


func _refresh_album() -> void:
	_status.text = ALBUM_HINT
	var visible_originals: Dictionary[int, Texture2D] = {}
	for i in _page_sample.size():
		if _photos[i].texture != null:
			visible_originals[_page_sample[i]] = _photos[i].texture
	_press_sample.clear()
	_page_sample.clear()
	for i in PAGE_SIZE:
		var index := _page * PAGE_SIZE + i
		var exists := index < _slots.size()
		var sample := _slots[index] if exists else -1
		var tile := _tiles[i]
		_page_sample.append(sample)
		tile.visible = exists
		tile.disabled = sample < 0
		_expand_marks[i].hide()
		_lock_marks[i].visible = exists and sample < 0
		_photos[i].texture = _album_texture(sample, visible_originals) if sample >= 0 else null
		_photos[i].visible = sample >= 0
		tile.tooltip_text = "查看大图" if sample >= 0 else ""
	_prev_page.disabled = _page == 0
	_next_page.disabled = _page == _last_page()
	_page_count.text = "%d / %d" % [_page + 1, _last_page() + 1] if not _slots.is_empty() else "–"
	_empty.visible = _slots.is_empty()


func _arm_tile(i: int) -> void:
	if not _viewer.visible and _page_sample[i] >= 0:
		_press_sample[i] = _page_sample[i]


func _open_tile(i: int) -> void:
	if _viewer.visible:
		return
	var sample: int = _press_sample.get(i, -1)
	_press_sample.erase(i)
	if sample < 0 or sample != _page_sample[i]:
		return
	var original := _photos[i].texture
	if original == null:
		_status.text = "样片原图暂不可用"
		return
	_focus_before_viewer = _tiles[i]
	_artwork.texture = original
	_port_pixels = Vector2.ZERO
	_album.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	_viewer.show()
	_layout_viewer(true)
	_viewer.grab_focus()


func _album_texture(sample: int, visible_originals: Dictionary[int, Texture2D]) -> Texture2D:
	if visible_originals.has(sample):
		return visible_originals[sample]
	var name: String = SOURCE_FILES[SAMPLE_IDS[sample]]
	var path := ProjectSettings.globalize_path("res://").path_join(SOURCE_LIBRARY).path_join(name).simplify_path()
	if not FileAccess.file_exists(path):
		return null
	var original := Image.new()
	if original.load(path) != OK:
		return null
	return ImageTexture.create_from_image(original)


func _resize_viewer() -> void:
	if _viewer.visible and _artwork.texture != null:
		_layout_viewer.call_deferred(false)


func _layout_viewer(initial: bool) -> void:
	if not _viewer.visible or _artwork.texture == null:
		return
	_cancel_drag()
	var scale := _pixel_scale()
	var source_size := _artwork.texture.get_size()
	var display_pixels := (_photo_port.size * scale).round()
	_artwork.size = source_size / scale
	if initial:
		_pan_pixels = (display_pixels - source_size) * 0.5
	else:
		_pan_pixels += (display_pixels - _port_pixels) * 0.5
	_port_pixels = display_pixels
	_apply_pan()
	_photo_port.mouse_default_cursor_shape = CURSOR_DRAG if _can_pan() else CURSOR_ARROW


func _pixel_scale() -> Vector2:
	var screen := _photo_port.get_screen_transform()
	return Vector2(screen.x.length(), screen.y.length())


func _can_pan() -> bool:
	var source_size := _artwork.texture.get_size()
	return source_size.x > _port_pixels.x or source_size.y > _port_pixels.y


func _apply_pan() -> void:
	var spare := _port_pixels - _artwork.texture.get_size()
	_pan_pixels = Vector2(_pan_axis(_pan_pixels.x, spare.x), _pan_axis(_pan_pixels.y, spare.y))
	var screen := _photo_port.get_screen_transform()
	# Snap the first displayed texel to a physical output pixel.
	var snap := screen.origin.ceil() - screen.origin
	_artwork.position = (_pan_pixels + snap) / _pixel_scale()


func _pan_axis(current: float, spare: float) -> float:
	if spare >= 0.0:
		return roundf(spare * 0.5)
	return clampf(roundf(current), spare, 0.0)


func _drag_photo(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed and _can_pan():
			_dragging = true
			_drag_origin = _pan_pixels
			_drag_mouse_origin = event.position
			_photo_port.mouse_default_cursor_shape = CURSOR_MOVE
		elif not event.pressed:
			_cancel_drag()
		_photo_port.accept_event()
	elif event is InputEventMouseMotion and _dragging:
		_pan_pixels = _drag_origin + (event.position - _drag_mouse_origin) * _pixel_scale()
		_apply_pan()
		_photo_port.accept_event()


func _cancel_drag() -> void:
	_dragging = false
	if _artwork.texture != null:
		_photo_port.mouse_default_cursor_shape = CURSOR_DRAG if _can_pan() else CURSOR_ARROW


func _end_viewer() -> void:
	_cancel_drag()
	_artwork.texture = null
	_viewer.hide()
	_album.focus_behavior_recursive = FOCUS_BEHAVIOR_INHERITED


func _return_to_album() -> void:
	_end_viewer()
	if is_instance_valid(_focus_before_viewer) and _focus_before_viewer.is_visible_in_tree():
		_focus_before_viewer.grab_focus()
	_focus_before_viewer = null


func _layer(node_name: String) -> Control:
	var group := _group(self, node_name, Rect2(0, 0, 1280, 960))
	_patch(group, Rect2(0, 0, 1280, 960), OUTER)
	_panel(group, Rect2(24, 24, 1232, 912), _flat(PAPER, LINE, 1, 0))
	return group


func _group(parent: Control, node_name: String, bounds: Rect2) -> Control:
	var group := Control.new()
	group.name = node_name
	_place(parent, group, bounds)
	return group


func _picture(parent: Control, node_name: String, bounds: Rect2) -> TextureRect:
	var image := TextureRect.new()
	image.name = node_name
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_place(parent, image, bounds)
	return image


func _make_button(parent: Control, node_name: String, caption: String, bounds: Rect2, small := false) -> Button:
	var button := SystemButton.new()
	button.name = node_name
	button.text = caption
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	button.add_theme_font_override("font", _regular)
	button.add_theme_font_size_override("font_size", 17 if small else 18)
	button.add_theme_color_override("font_color", INK)
	button.add_theme_color_override("font_hover_color", INK)
	button.add_theme_color_override("font_pressed_color", INK)
	button.add_theme_color_override("font_focus_color", INK)
	button.add_theme_color_override("font_disabled_color", Color("#928678"))
	button.normal_skin = _flat(BUTTON, LINE)
	button.selected_skin = _flat(Color("#f4dfce"), RED, 2)
	button.held_skin = _flat(Color("#e9c7ae"), RED, 2)
	button.add_theme_stylebox_override("normal", button.normal_skin)
	button.add_theme_stylebox_override("pressed", button.selected_skin)
	button.add_theme_stylebox_override("hover", _flat(Color("#f4e2d1"), RED))
	button.add_theme_stylebox_override("disabled", _flat(FOOTER, LINE))
	button.add_theme_stylebox_override("focus", _flat(Color.TRANSPARENT, RED))
	button.mouse_entered.connect(func() -> void:
		if not button.disabled:
			hover_requested.emit()
	)
	button.button_down.connect(down_requested.emit)
	_place(parent, button, bounds, Control.MOUSE_FILTER_STOP)
	return button


func _image_box(texture: Texture2D, tint: Color) -> StyleBoxTexture:
	var skin := StyleBoxTexture.new()
	skin.texture = texture
	skin.modulate_color = tint
	return skin


func _flat(fill: Color, border: Color, width := 1, corner := 5) -> StyleBoxFlat:
	var skin := StyleBoxFlat.new()
	skin.bg_color = fill
	skin.border_color = border
	skin.set_border_width_all(width)
	skin.set_corner_radius_all(corner)
	return skin


func _panel(parent: Control, bounds: Rect2, style: StyleBox) -> Panel:
	var panel := Panel.new()
	panel.add_theme_stylebox_override("panel", style)
	_place(parent, panel, bounds)
	return panel


func _patch(parent: Control, bounds: Rect2, color: Color) -> ColorRect:
	var patch := ColorRect.new()
	patch.color = color
	_place(parent, patch, bounds)
	return patch


func _label(parent: Control, node_name: String, caption: String, bounds: Rect2,
		pixels: int, bold := false) -> Label:
	var label := Label.new()
	label.name = node_name
	label.text = caption
	label.add_theme_font_override("font", _bold if bold else _regular)
	label.add_theme_font_size_override("font_size", pixels)
	label.add_theme_color_override("font_color", INK)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_place(parent, label, bounds)
	return label


func _place(parent: Control, child: Control, bounds: Rect2, filter := Control.MOUSE_FILTER_IGNORE) -> void:
	child.mouse_filter = filter
	child.position = bounds.position
	child.size = bounds.size
	parent.add_child(child)
