extends Control

signal product_selected(id: String)

const DataPaths := preload("res://formal/data_paths.gd")
const MAIN := "main"
const PRELUDE := "prelude-intake"

const H := preload("res://formal/ui/h12.gd")
const Canvas := preload("res://formal/ui/h12_canvas.gd")
var _pad_button: Button
var _pad_device := -1
@onready var _sheet := Panel.new()


func _enter_tree() -> void:
	Input.joy_connection_changed.connect(_joy_connection_changed)


func _exit_tree() -> void:
	Input.joy_connection_changed.disconnect(_joy_connection_changed)


func _watch_accept(button: Button) -> void:
	button.gui_input.connect(_remember_accept.bind(button))
	button.button_up.connect(_forget_accept.bind(button))


func _remember_accept(event: InputEvent, button: Button) -> void:
	if event is InputEventJoypadButton and event.is_action_pressed("ui_accept") and not button.button_pressed:
		_pad_button = button
		_pad_device = event.device


func _forget_accept(button: Button) -> void:
	if _pad_button == button:
		_pad_button = null
		_pad_device = -1


func _joy_connection_changed(device: int, connected: bool) -> void:
	if not connected and device == _pad_device:
		if is_instance_valid(_pad_button):
			_cancel_accept(_pad_button)
		_pad_button = null
		_pad_device = -1


func _notification(what: int) -> void:
	if what != NOTIFICATION_APPLICATION_PAUSED and what != NOTIFICATION_WM_WINDOW_FOCUS_OUT and what != NOTIFICATION_PAUSED:
		return
	if not is_inside_tree() or (what == NOTIFICATION_PAUSED and not get_tree().paused):
		return
	var button := get_viewport().gui_get_focus_owner() as Button
	if button and is_ancestor_of(button):
		_cancel_accept(button)


func _cancel_accept(button: Button) -> void:
	if button.button_pressed and button.has_focus() and not button.toggle_mode:
		# Cancel the press without activating the item. Startup waits for
		# all buttons to be up before reparenting the title into Player.
		button.release_focus()
		button.grab_focus()


func _ready() -> void:
	for button: Button in find_children("*", "Button", true, false):
		_watch_accept(button)
	if get_parent() is Control:
		Canvas.install(get_parent())
	$Card/Name.text="选择篇目"
	$Card/Edition.text="Stories"
	H.font($Card/Name,39,H.INK)
	H.font($Card/Edition,19,H.RED,"roman")
	H.font($Card/Status,18,H.RED,"sans")
	for label:Label in [$Card/Name,$Card/Edition,$Card/Status]:
		label.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
		label.mouse_filter=MOUSE_FILTER_IGNORE
	var back:Button=$Card/Actions/Back
	back.text="返回"
	back.tooltip_text="返回标题"
	back.accessibility_name=back.tooltip_text
	back.icon=H.icon("back",26)
	H.button(back,"flat",20)
	$Card/Actions.alignment=BoxContainer.ALIGNMENT_END
	back.custom_minimum_size=Vector2(107,48)
	_sheet.name="Paper"
	_sheet.mouse_filter=MOUSE_FILTER_IGNORE
	$Card.add_child(_sheet)
	$Card.move_child(_sheet,0)
	_sheet.add_theme_stylebox_override("panel",H.box(H.PAPER,H.RULE,1,11,19))
	H.pic(_sheet,H.sticker("bird"),Rect2(36,34,40,30))
	_sheet.draw.connect(func()->void:
		_sheet.draw_line(Vector2(38,91),Vector2(628,91),H.RULE)
		_sheet.draw_line(Vector2(508,32),Vector2(508,66),H.RULE))
	$Card/Products.add_theme_constant_override("separation",16)
	_layout_products()
	$Card.visibility_changed.connect(func() -> void:
		if not $Card.visible:
			$Shade.hide()
			$Backdrop.hide()
		else:
			_looking = false
			_look_focus = null
			prepare_backdrop()
			_layout_products()
			H.fade_in($Card))
	$Card/Status.minimum_size_changed.connect(_layout_products)
	# A data failure can raise a card or status during the early title handoff.
	$Artwork.visibility_changed.connect(func() -> void:
		if _looking and $Artwork.visible:
			_looking = false
			_look_focus = null
			$Backdrop.hide())
	$Artwork/Status.visibility_changed.connect(func() -> void:
		if _looking and $Artwork/Status.visible and not $Card.visible:
			_restore_artwork())
	$Shade.hide()
	$Backdrop.hide()

var _buttons: Dictionary = {}
var _backdrop_checked := false
var _looking := false
var _look_focus: Control


func _title_input_available() -> bool:
	if not is_visible_in_tree() or $Card.visible: return false
	var host := get_parent()
	if host.has_node("SystemSheet"): return false
	if host.has_method("_title_product_requested"):
		return host._overlay == null and not host._confirm.visible and not host._progress_modes.busy \
				and host._pending_title_action < 0 and host._pending_title_product.is_empty()
	return true


func _unhandled_key_input(event:InputEvent) -> void:
	# A player-defined shortcut or an open screen always has priority over H.
	if not event is InputEventKey or event.keycode != KEY_H or not event.pressed or event.echo \
			or event.ctrl_pressed or event.meta_pressed or event.alt_pressed or not _title_input_available():
		return
	if _looking:
		_restore_artwork()
	elif $Artwork.visible and not $Artwork/Status.visible and not $Artwork.has_pressed_button():
		_look_focus = get_viewport().gui_get_focus_owner()
		if _look_focus != null and not $Artwork.is_ancestor_of(_look_focus): return
		_looking = true
		prepare_backdrop()
		$Shade.hide()
		$Artwork.hide()
	else:
		return
	get_viewport().set_input_as_handled()


func _input(event:InputEvent) -> void:
	if not _looking or not _title_input_available() or event.is_echo(): return
	var click: bool = event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.pressed
	if click or event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel"):
		get_viewport().set_input_as_handled()
		_restore_artwork()


func _restore_artwork() -> void:
	_looking = false
	$Backdrop.hide()
	$Artwork.show()
	if _look_focus is Button and not _look_focus.disabled:
		_look_focus.grab_focus()
	else:
		$Artwork/Menu/Button1.grab_focus()
	_look_focus = null
	H.fade_in($Artwork,.14)


func show_products() -> void:
	if _buttons.is_empty():
		set_products(read_early_products(), false)
	prepare_backdrop()
	$Artwork.hide()
	$Card.show()
	for button: Button in $Card/Products.get_children():
		if not button.disabled:
			button.grab_focus()
			break


func show_menu() -> void:
	$Card.hide()
	$Artwork.show()
	$Artwork/Menu/Button1.grab_focus()


func set_products(entries: Array[Dictionary], disabled: bool) -> void:
	var retained := {}
	for entry: Dictionary in entries:
		var id: String = entry.id
		if id.is_empty() or id == "replay" or retained.has(id):
			continue
		var button: Button = _buttons.get(id)
		if button == null:
			button = Button.new()
			if is_node_ready():
				_watch_accept(button)
			H.button(button,"normal",28)
			button.custom_minimum_size.y = 76
			button.add_theme_font_override("font",H.tracked(H.face_for("hui"),2))
			button.icon_alignment=HORIZONTAL_ALIGNMENT_RIGHT
			button.icon=H.icon("right",24)
			button.alignment=HORIZONTAL_ALIGNMENT_CENTER
			H.pic(button,H.sticker("prelude" if id==PRELUDE else "common"),Rect2(21,12,55,52)).stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED
			button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
			button.set_meta("product_id", id)
			button.pressed.connect(product_selected.emit.bind(id))
			$Card/Products.add_child(button)
		button.text = entry.label
		button.disabled = disabled
		$Card/Products.move_child(button, retained.size())
		retained[id] = button
	for id: String in _buttons:
		if not retained.has(id):
			$Card/Products.remove_child(_buttons[id])
			_buttons[id].queue_free()
	_buttons = retained
	_layout_products()


func set_status(message:String) -> void:
	$Card/Status.text=message
	# An empty and a single-line Label have the same minimum height. Reserve
	# the status row explicitly even if no minimum-size signal is emitted.
	if $Card.visible:_layout_products()


func _layout_products() -> void:
	if _sheet == null:
		return # _ready lays out entries supplied before the panel enters the tree.
	# The same panel survives the startup handoff. Size it from the admitted
	# buttons each time, without accumulating offsets when products refresh.
	var products: VBoxContainer = $Card/Products
	var rows := products.get_minimum_size().y
	var status:Label=$Card/Status
	var extra:=0. if status.text.is_empty() else maxf(60.,status.get_minimum_size().y+12.)
	var height:=156.+rows+extra
	H.rect($Card,307,roundf((960.-height)*.5),666,height)
	H.rect(_sheet,0,0,666,height)
	H.rect($Card/Name,90,17,200,61)
	H.rect($Card/Edition,269,24,161,55)
	H.rect($Card/Actions,518,25,110,48)
	H.rect(products,38,119,590,rows)
	H.rect(status,38,132.+rows,590,maxf(0.,extra-12.))


func has_product(id: String) -> bool:
	return _buttons.has(id) and not _buttons[id].disabled


func read_early_products() -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	var path := DataPaths.flow_dir().path_join("产品入口.json")
	if FileAccess.file_exists(path):
		var index: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
		if index is Dictionary and index.get("schema") == "g01-product-entries/1" and index.get("entries") is Array:
			for entry: Variant in index.entries:
				if entry is Dictionary and entry.get("id") == MAIN and entry.get("listing") == "always":
					result.append({"id": MAIN, "label": str(entry.get("label", MAIN))})
	# The final Player still admits the Prelude entry and any selected product.
	var data := DataPaths.root()
	if (FileAccess.file_exists(data.path_join("prelude-opening.json"))
			and FileAccess.file_exists(data.path_join("prelude-chapters/prelude-six-main-entries-r02.json"))
			and FileAccess.file_exists(data.get_base_dir().path_join("prelude-source/resource-review/full-flow-shell-next/registry.json"))):
		result.append({"id": PRELUDE, "label": "我们没有翅膀 前奏诗"})
	return result


func prepare_backdrop() -> void:
	# Share the full title illustration. Hiding Artwork also removes
	# its seven interactive targets from keyboard, pointer and gamepad focus.
	$Backdrop.show()
	$Shade.show()
	if _backdrop_checked:return
	_backdrop_checked=true
	$Backdrop.texture=$Artwork/TwinCity.texture
	$Backdrop.stretch_mode=TextureRect.STRETCH_SCALE
	$Shade.texture=null
	var shade:=ColorRect.new()
	$Shade.add_child(shade)
	shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	shade.mouse_filter=MOUSE_FILTER_IGNORE
	H.veil(shade)
