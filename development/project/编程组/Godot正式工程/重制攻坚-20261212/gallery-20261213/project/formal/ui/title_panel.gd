extends Control

signal product_selected(id: String)

const DataPaths := preload("res://formal/data_paths.gd")
const BackgroundDecode := preload("res://formal/ot_opening_background_decode.gd")
const MAIN := "main"
const PRELUDE := "prelude-intake"
const BACKDROP_SHA := "637052e335dfc2817fcb41135b583374dd6369412c8ec7f2226c662902f29b32"

const H := preload("res://formal/ui/h12.gd")
const Canvas := preload("res://formal/ui/h12_canvas.gd")
@onready var _sheet := ColorRect.new()
var _notice:Control
var _notice_motion: Tween
var _notice_reduced := false
var _skip_requested := false
var _skip_held := {}
var _has_noticed := false

func _ready() -> void:
	if get_parent() is Control:
		Canvas.install(get_parent())
	H.font($Card/Name,59,H.INK)
	H.font($Card/Edition,27,H.RED)
	H.font($Card/Status,18,H.RED,"sans")
	H.button($Card/Actions/Back,"flat")
	_sheet.name = "Paper"
	$Card.add_child(_sheet)
	$Card.move_child(_sheet,0)
	H.sheet(_sheet,2,H.PAPER,9,17,48)
	_layout_products()
	$Card.visibility_changed.connect(func() -> void:
		if $Card.visible:
			H.fade_in($Card))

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
	var sky := H.pic(_notice,H.art("ef10.jpg"),Rect2(0,0,1280,960))
	sky.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	var wash := GradientTexture2D.new()
	wash.gradient = Gradient.new()
	wash.gradient.colors = PackedColorArray([Color("#e9f6ffa1"), Color("#fff9eef7")])
	wash.fill_from = Vector2(0,0)
	wash.fill_to = Vector2(0,.78)
	H.pic(_notice,wash,Rect2(0,0,1280,960))
	# Original 900×317 artwork. Its alpha-weighted ink centroid is (408.42, 152.13).
	# Place that point on the stage axis, leaving the long right feather intact.
	var logo := H.pic(_notice,preload("res://assets/logo.png"),Rect2(322,286,700,247))
	logo.name = "Logo"
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	H.label(_notice,"为了获得更好的阅读体验，建议佩戴耳机。",Rect2(0,583,1280,48),27,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	H.label(_notice,"游戏会自动记录阅读进度。显示自动存档标记时，请勿关闭游戏。",Rect2(0,631,1280,48),27,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)

	# Start on pale paper. Artwork remains opaque underneath throughout the dissolve.
	_notice_motion = create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	if not reduced:
		var veil := ColorRect.new()
		veil.name = "Paper"
		veil.color = H.PAPER
		veil.mouse_filter = MOUSE_FILTER_IGNORE
		_notice.add_child(veil)
		veil.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
		_notice_motion.tween_property(veil,"modulate:a",0.,.32)
	_notice_motion.tween_interval(1.85)
	if not reduced:
		_notice_motion.tween_property(_notice,"modulate:a",0.,.34)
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
			H.button(button,"normal",25)
			button.custom_minimum_size.y = 56
			button.alignment = HORIZONTAL_ALIGNMENT_LEFT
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


func _layout_products() -> void:
	if _sheet == null:
		return # _ready lays out entries supplied before the panel enters the tree.
	# The same panel survives the startup handoff. Size it from the admitted
	# buttons each time, without accumulating offsets when products refresh.
	var products: VBoxContainer = $Card/Products
	var rows := products.get_minimum_size().y
	var back_y := 152. + rows + 24.
	var height := back_y + 162.
	H.rect($Card,81,roundf((960.-height)*.5)+21.,548,height-21.)
	H.rect(_sheet,-39,-21,625,height)
	H.rect(products,0,152,548,rows)
	H.rect($Card/Actions,0,back_y,548,46)
	H.rect($Card/Status,0,back_y+54.,548,62)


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
	var node: TextureRect = $Backdrop
	if node.texture != null or _backdrop_checked:
		return
	_backdrop_checked = true
	var path := DataPaths.root().path_join("image-library/objects/63/" + BACKDROP_SHA + ".png")
	var job := BackgroundDecode.Job.new(path,
		{"sha256": BACKDROP_SHA, "bytes": 3358600, "raster_size": [1920, 1440]})
	job.decode()
	var image := job.decoded_image()
	if image != null:
		node.texture = ImageTexture.create_from_image(image)

