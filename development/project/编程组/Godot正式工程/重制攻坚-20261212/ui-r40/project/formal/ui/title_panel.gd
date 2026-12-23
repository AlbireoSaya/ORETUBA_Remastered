extends Control

signal product_selected(id: String)

const DataPaths := preload("res://formal/data_paths.gd")
const MAIN := "main"
const PRELUDE := "prelude-intake"

const H := preload("res://formal/ui/h12.gd")
const Canvas := preload("res://formal/ui/h12_canvas.gd")
@onready var _sheet := Panel.new()
var _notice:Control
var _notice_motion: Tween
var _notice_reduced := false
var _skip_requested := false
var _skip_held := {}
var _has_noticed := false

func _ready() -> void:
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
			prepare_backdrop()
			_layout_products()
			H.fade_in($Card))
	$Card/Status.minimum_size_changed.connect(_layout_products)
	$Shade.hide()
	$Backdrop.hide()

func startup_notice(reduced: bool = H.reduced) -> void:
	if _has_noticed:
		return
	_has_noticed = true
	_notice_reduced = reduced
	_notice = Control.new()
	_notice.name = "StartupNotice"
	add_child(_notice)
	_notice.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_notice.mouse_filter = MOUSE_FILTER_STOP
	var veil := ColorRect.new()
	_notice.add_child(veil)
	veil.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	veil.mouse_filter=MOUSE_FILTER_IGNORE
	H.veil(veil)
	var card := Panel.new()
	_notice.add_child(card)
	H.rect(card,327,347,626,266)
	card.add_theme_stylebox_override("panel",H.box(H.PAPER,H.RULE,1,10,18))
	H.pic(card,H.icon("quill",42),Rect2(38,35,32,32),H.RED)
	H.label(card,"开始之前",Rect2(85,23,320,55),31,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	H.label(card,"建议佩戴耳机。显示自动存档标记时，请勿退出游戏。",Rect2(40,96,548,65),19,H.INK,"sans")
	card.draw.connect(func() -> void:
		for y in [86,168]:
			card.draw_line(Vector2(40,y),Vector2(586,y),H.RULE))
	for close:bool in [false,true]:
		var button := Button.new()
		card.add_child(button)
		H.button(button,"flat" if close else "dark",20)
		button.icon = H.icon("close" if close else "start",19)
		button.text = "" if close else "进入标题"
		button.accessibility_name = "关闭" if close else "进入标题"
		H.rect(button,545 if close else 424,33 if close else 189,40 if close else 162,42)
		button.pressed.connect(_skip_notice)
		if not close: button.grab_focus()
	# Preserve the early playback handoff and matching release suppression.
	_notice_motion = create_tween()
	if not reduced: H.fade_in(card,.22)
	_notice_motion.tween_interval(2.5)
	if not reduced: _notice_motion.tween_property(_notice,"modulate:a",0.,.34)
	_notice_motion.tween_callback(dismiss_startup_notice)

func startup_notice_active() -> bool:
	return is_instance_valid(_notice) and _notice.visible

func dismiss_startup_notice() -> void:
	if not startup_notice_active():
		return
	_notice_motion.kill()
	_notice.hide()
	_notice.queue_free()
	_notice = null
	if not $Artwork/Menu/Button1.disabled:
		$Artwork/Menu/Button1.grab_focus()

func _skip_notice() -> void:
	if _skip_requested:
		return
	_skip_requested = true
	if _notice_reduced:
		dismiss_startup_notice()
		return
	# Preserve the current opacity if the press arrives mid-transition.
	_notice_motion.kill()
	_notice_motion = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_notice_motion.tween_property(_notice,"modulate:a",0.,.14 * _notice.modulate.a)
	_notice_motion.tween_callback(dismiss_startup_notice)

func _input(event: InputEvent) -> void:
	if not startup_notice_active() and _skip_held.is_empty():
		return
	var id: String
	if event is InputEventKey:
		id = "key:%d" % event.keycode
	elif event is InputEventJoypadButton:
		id = "pad:%d:%d" % [event.device,event.button_index]
	elif event is InputEventMouseButton:
		id = "mouse:%d" % event.button_index
	elif event is InputEventScreenTouch:
		id = "touch:%d" % event.index
	else:
		return
	# The Title node survives the Player handoff. Consume the matching release
	# (and key repeats) even if the splash finished while the control was down.
	if _skip_held.has(id):
		if not event.is_pressed() or event.is_canceled():
			_skip_held.erase(id)
		elif not event.is_echo() and not startup_notice_active():
			_skip_held.erase(id) # A lost focus release must not eat a fresh press.
			return
		get_viewport().set_input_as_handled()
		return
	if not startup_notice_active():
		return
	if event is InputEventMouseButton and get_viewport().gui_get_hovered_control() is Button and _notice.is_ancestor_of(get_viewport().gui_get_hovered_control()):
		return
	get_viewport().set_input_as_handled()
	if not event.is_pressed() or event.is_echo() or event.is_canceled():
		return
	if event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel") or event is InputEventScreenTouch or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT):
		_skip_held[id] = true
		_skip_notice()

var _buttons: Dictionary = {}
var _backdrop_checked := false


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
	# Share the original watercolor title texture. Hiding Artwork also removes
	# its seven interactive targets from keyboard, pointer and gamepad focus.
	$Backdrop.show()
	$Shade.show()
	if _backdrop_checked:return
	_backdrop_checked=true
	$Backdrop.texture=$Artwork/TwinCity.texture
	$Backdrop.stretch_mode=TextureRect.STRETCH_SCALE
	$Shade.texture=null
	var paper:=H.pic($Backdrop,H.paper_texture(),Rect2(0,840.*8./9.,1280,240.*8./9.))
	paper.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var shade:=ColorRect.new()
	$Shade.add_child(shade)
	shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	shade.mouse_filter=MOUSE_FILTER_IGNORE
	H.veil(shade)
