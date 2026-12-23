extends Control

const TitleButton = preload("res://title_button.gd")
const DIALOGUE_SCENE := "res://dialogue/dialogue.tscn"
const TITLE_FONT = preload("res://assets/huiwen.ttf")
const SystemPanels = preload("res://system/system_panels.gd")
const LABELS = ["开始游戏", "继续游戏", "流程图", "鉴赏模式", "设置", "退出游戏"]
const ROW_SIZE := Vector2(256.0, 50.0)
const ROW_STEP = 78.0
const VIEWPORT_WIDTH := 1280
const PAN_SECONDS = 84.0

@onready var background: Sprite2D = $Background
@onready var menu: Control = $Menu
@onready var click: AudioStreamPlayer = $Click

var _leaving := false
var _system := SystemPanels.new()


func _ready() -> void:
	_system.name = "SystemPanels"
	_system.z_index = 10

	var font := FontVariation.new()
	var bundled_font: FontFile = TITLE_FONT
	bundled_font.allow_system_fallback = false
	font.base_font = bundled_font
	font.variation_embolden = 0.583

	for index in LABELS.size():
		var button := TitleButton.new()
		button.name = "Button%d" % (index + 1)
		button.caption = LABELS[index]
		button.font = font
		button.size = ROW_SIZE
		button.position = Vector2((menu.size.x - ROW_SIZE.x) * 0.5, ROW_STEP * index)
		button.activated.connect(_on_menu_activated.bind(index))
		menu.add_child(button)

	add_child(_system)
	_system.slot_requested.connect(_load_from_slot)
	_system.setting_changed.connect(_apply_settings)
	_system.closed.connect(_restore_title_menu)

	_apply_settings("", null)

	# BG63 has 328 pixels of source image to the right of the starting crop.
	var end_x := VIEWPORT_WIDTH - background.texture.get_width()
	var pan := create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	pan.tween_property(background, "position:x", end_x, PAN_SECONDS)


func _on_menu_activated(index: int) -> void:
	if _leaving or _system.is_open():
		return

	var gain := _system.audio_scale("ui_volume")
	if gain > 0:
		click.volume_linear = gain
		click.play()
	if index == 2:
		if _system.open_flow():
			menu.hide()
		return
	if index == 3:
		if _system.open_gallery():
			menu.hide()
		return
	if index == 1 or index == 4:
		var opened := _system.open_storage("load", false) if index == 1 else _system.open_settings()
		if opened:
			menu.hide()
		return
	if index != 0 and index != LABELS.size() - 1:
		return
	_leaving = true
	await get_tree().create_timer(click.stream.get_length()).timeout
	if index == 0:
		get_tree().change_scene_to_file(DIALOGUE_SCENE)
	else:
		get_tree().quit()


func _unhandled_input(event: InputEvent) -> void:
	if _system.is_open() and event.is_action_pressed("ui_cancel"):
		_system.cancel()
		get_viewport().set_input_as_handled()


func _load_from_slot(index: int) -> void:
	if _leaving:
		return
	var record := _system.store.slot(index)
	if record.is_empty():
		return
	_leaving = true
	get_tree().set_meta("trial_pending_saved_record", record)
	get_tree().change_scene_to_file.call_deferred(DIALOGUE_SCENE)


func _restore_title_menu() -> void:
	menu.show()


func _apply_settings(_key: String, _value: Variant) -> void:
	var brightness: float = _system.value("brightness", 1.0)
	background.modulate = Color(brightness, brightness, brightness)
	if _system.audio_scale("ui_volume") <= 0.0:
		click.stop()

