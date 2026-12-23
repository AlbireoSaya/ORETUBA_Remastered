extends "res://main.gd"
## Only the independent study points to this subclass. Use the existing
## transient studio slot so the title keeps its own clock, cache and controls.

const Gallery := preload("res://motion/gateway/gallery.gd")
var _trial := {"endings": {}, "bookmarks": {}, "voice": true, "last": "portraits"}
var _hint: Label


func _process(delta: float) -> void:
	super._process(delta)
	var hovered: bool = _actor == null and _menu_enabled and focus == 4 and (
		_menu.get("_pointer") == 4 or bool(_menu.get("_keyboard"))
	)
	if not hovered:
		if _hint != null:
			_hint.hide()
		return
	if _hint == null:
		_hint = Label.new()
		_hint.name = "GalleryGuide"
		_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_hint.position = Vector2(354, 988)
		_hint.size = Vector2(732, 60)
		_hint.text = "L  立绘与事件 CG      0  明日香教室      U  标题解锁模拟"
		_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_hint.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		_hint.add_theme_font_override("font", Gallery.Sheet.ui_font())
		_hint.add_theme_font_size_override("font_size", 23)
		_hint.add_theme_color_override("font_color", Color("21455c"))
		var card := StyleBoxFlat.new()
		card.bg_color = Color("f6fcfcf2")
		card.set_corner_radius_all(18)
		_hint.add_theme_stylebox_override("normal", card)
		_hint.z_index = 4
		add_child(_hint)
	_hint.show()


func _open_gallery(tab: String) -> void:
	if _actor is Gallery:
		_actor.call("switch_tab", tab)
		return
	if _actor != null:
		_leave_actor()
	var browser := Gallery.new()
	browser.name = "Gallery"
	browser.size = PAGE
	browser.z_index = 5
	add_child(browser)
	_actor = browser
	_finish_reveal()
	_active.park()
	if _menu != null:
		_menu.call("set_enabled", false)
		_menu.hide()
	_menu_enabled = false
	if _overlay != null:
		_overlay.call("sync", _active.scene_index != 1, false, -1)
	browser.leave.connect(_close_gallery)
	browser.setup(_trial, tab)


func _close_gallery(index: int = -1) -> void:
	if not _actor is Gallery:
		return
	_leave_actor()
	if index >= 0 and index < SCENE_IDS.size():
		scene_index = index
		title = true
		panel = false
		notice = -1
	_sync()


func _on_menu_action(index: int) -> void:
	if index == 4 and _menu_enabled:
		action("gallery")
	else:
		super._on_menu_action(index)


func action(command: String) -> void:
	match command:
		"gallery":
			_open_gallery(_trial.last)
		"unlocks":
			_open_gallery("unlocks")
		_:
			super.action(command)


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed:
		super._input(event)
		return
	if _actor is Gallery and _actor.call("is_typing"):
		# A focused search field owns digits, shortcut letters and IME input.
		if event.keycode == KEY_ESCAPE:
			_actor.call("end_search")
			get_viewport().set_input_as_handled()
		return
	if event.alt_pressed or event.ctrl_pressed or event.meta_pressed:
		return
	var key: int = event.keycode if event.keycode != KEY_NONE else event.physical_keycode
	if _actor is Gallery:
		if event.echo:
			return
		if key == KEY_F11:
			_fullscreen()
		elif (key >= KEY_0 and key <= KEY_9) or (key >= KEY_KP_0 and key <= KEY_KP_9):
			_close_gallery()
			super._input(event)
			return
		else:
			_actor.call("handle_key", key)
		get_viewport().set_input_as_handled()
		return
	if not event.echo and (key == KEY_L or key == KEY_U):
		action("gallery" if key == KEY_L else "unlocks")
		get_viewport().set_input_as_handled()
		return
	super._input(event)


func gallery_choose(id: String) -> bool:
	return _actor is Gallery and _actor.call("choose", id)


func gallery_command(command: String) -> void:
	if _actor is Gallery:
		_actor.call("command", command)


func probe_state() -> Dictionary:
	var result := super.probe_state()
	var browsing: bool = _actor is Gallery
	result.gallery = result.actor_state if browsing else {}
	if browsing:
		result.actor = false
		result.actor_state = {}
	return result
