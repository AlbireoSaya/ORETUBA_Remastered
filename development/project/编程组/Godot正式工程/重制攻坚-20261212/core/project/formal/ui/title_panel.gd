extends Control

signal product_selected(id: String)

const FX := preload("res://formal/ui/interface_audio.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const BackgroundDecode := preload("res://formal/ot_opening_background_decode.gd")
const MAIN := "main"
const PRELUDE := "prelude-intake"
const REPLAY := "replay"
const BACKDROP_SHA := "637052e335dfc2817fcb41135b583374dd6369412c8ec7f2226c662902f29b32"

const H := preload("res://formal/ui/h12.gd")
const Canvas := preload("res://formal/ui/h12_canvas.gd")
var _notice:Control
var _dismiss_held := false
var _has_noticed := false

func _ready() -> void:
	if get_parent() is Control:
		Canvas.install(get_parent())
	H.font($Card/Name,59,H.INK)
	H.font($Card/Edition,27,H.RED)
	H.font($Card/Status,18,H.RED,"sans")
	H.button($Card/Actions/Back,"flat")
	var sheet := ColorRect.new()
	$Card.add_child(sheet)
	$Card.move_child(sheet,0)
	H.rect(sheet,-39,-21,625,674)
	H.sheet(sheet,2,H.PAPER,9,17,48)
	$Card.visibility_changed.connect(func() -> void:
		if $Card.visible:
			H.fade_in($Card))

func startup_notice() -> void:
	if _has_noticed:
		return
	_has_noticed = true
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
	var logo := H.pic(_notice,preload("res://assets/logo.png"),Rect2(292,201,695,267))
	logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	H.label(_notice,"为了获得更好的阅读体验，建议佩戴耳机。",Rect2(0,552,1280,49),27,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	H.label(_notice,"游戏会自动记录阅读进度。显示自动存档标记时，请勿关闭游戏。",Rect2(0,619,1280,36),20,Color("#3e586d"),"sans",HORIZONTAL_ALIGNMENT_CENTER)
	H.label(_notice,"来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode",Rect2(0,882,1280,50),16,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	var enter := Button.new()
	enter.name = "Enter"
	enter.text = "进入标题"
	_notice.add_child(enter)
	H.button(enter,"dark")
	enter.icon = H.icon("mail",21)
	H.rect(enter,556,699,168,48)
	enter.pressed.connect(dismiss_startup_notice)
	enter.grab_focus()
	_notice.gui_input.connect(func(event:InputEvent) -> void:
		if (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT or event is InputEventScreenTouch) and not event.is_pressed() and not event.is_canceled():
			_notice.accept_event()
			dismiss_startup_notice())

func startup_notice_active() -> bool:
	return is_instance_valid(_notice) and _notice.visible

func dismiss_startup_notice() -> void:
	if not startup_notice_active():
		return
	_notice.hide()
	_notice.queue_free()
	_notice = null
	FX.cue("ok")
	$Artwork/Menu/Button1.grab_focus()
	H.fade_in($Artwork,.17)

func _input(event: InputEvent) -> void:
	if _dismiss_held and (event.is_action("ui_accept") or event.is_action("ui_cancel")):
		if not event.is_pressed():
			_dismiss_held = false
		get_viewport().set_input_as_handled()
		return
	if not startup_notice_active():
		return
	if event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel"):
		_dismiss_held = true
		dismiss_startup_notice()
	if event is InputEventKey or event is InputEventJoypadButton:
		get_viewport().set_input_as_handled()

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
		if retained.has(id):
			continue
		var button: Button = _buttons.get(id)
		if button == null:
			button = Button.new()
			H.button(button,"normal",25)
			button.custom_minimum_size.y = 56
			button.alignment = HORIZONTAL_ALIGNMENT_LEFT
			button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
			if id != REPLAY:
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
	result.append({"id": REPLAY, "label": "回想（参考菜单）"})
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

