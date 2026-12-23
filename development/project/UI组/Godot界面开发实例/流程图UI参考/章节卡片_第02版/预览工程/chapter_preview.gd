extends Control

const CHAPTER = preload("res://chapter_card_art/styleboxes/chapter.tres")
const BRANCH = preload("res://chapter_card_art/styleboxes/branch.tres")
const CURRENT = preload("res://chapter_card_art/styleboxes/current.tres")
const LOCK = preload("res://chapter_card_art/textures/marker_lock.png")
const INK := Color("#162840")
const NOTE := Color("#594f42")
const LIGHT_TEXT := Color("#fff2de")
const CARD_HEIGHT := 78.0

var _font := SystemFont.new()
var _samples: Array[Label] = []


func _ready() -> void:
	_font.font_names = PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"])
	_caption("章节卡片", Rect2(80, 63, 440, 64), 45, INK)
	_caption("普通", Rect2(81, 226, 190, 43), 24, NOTE)
	_plate(CHAPTER, Rect2(318, 209, 786, CARD_HEIGHT), "黄金之鹰传说八十五章～茨瓦伊城堡的攻防～", INK)
	_plate(CHAPTER, Rect2(318, 317, 364, CARD_HEIGHT), "蝴蝶之梦", INK)
	_caption("分歧", Rect2(81, 474, 190, 43), 24, NOTE)
	_plate(BRANCH, Rect2(318, 457, 579, CARD_HEIGHT), "欢迎光临，小丫头大人", INK)
	_caption("当前", Rect2(81, 597, 190, 43), 24, NOTE)
	_plate(CURRENT, Rect2(318, 580, 423, CARD_HEIGHT), "序章～我的挚友与初恋之人～", LIGHT_TEXT)
	_caption("锁定", Rect2(81, 723, 190, 43), 24, NOTE)
	_plate(CHAPTER, Rect2(318, 706, 364, CARD_HEIGHT), "", INK)
	_lock_at(Vector2(500, 745))
	var args := OS.get_cmdline_user_args()
	if args.has("--capture"):
		get_window().set_flag(Window.FLAG_NO_FOCUS, true)
	if args.has("--verify") or args.has("--capture"):
		_verify.call_deferred(args.has("--capture"))


func _draw() -> void:
	draw_rect(Rect2(0, 0, 1280, 960), Color("#e7ddcd"))
	draw_rect(Rect2(36, 35, 1208, 890), Color("#f6eddf"))
	draw_rect(Rect2(36, 35, 1208, 890), Color("#ad9d85"), false, 1)
	draw_line(Vector2(79, 150), Vector2(1199, 150), Color("#a18d73"), 1)
	draw_line(Vector2(79, 428), Vector2(1199, 428), Color("#d5c7b3"), 1)
	draw_line(Vector2(79, 669), Vector2(1199, 669), Color("#d5c7b3"), 1)


func _plate(style: StyleBoxTexture, bounds: Rect2, chapter: String, color: Color) -> void:
	var panel := Panel.new()
	panel.add_theme_stylebox_override("panel", style)
	panel.position = bounds.position
	panel.size = bounds.size
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(panel)
	if chapter.is_empty():
		return
	var insets := Vector2(style.get_margin(SIDE_LEFT), style.get_margin(SIDE_TOP))
	var far_insets := Vector2(style.get_margin(SIDE_RIGHT), style.get_margin(SIDE_BOTTOM))
	var text_bounds := Rect2(bounds.position + insets, bounds.size - insets - far_insets)
	var label := _caption(chapter, text_bounds, 24, color, true)
	_samples.append(label)


func _caption(text: String, bounds: Rect2, pixels: int, color: Color, wraps := false) -> Label:
	var label := Label.new()
	label.text = text
	if wraps:
		label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", pixels)
	label.add_theme_color_override("font_color", color)
	label.position = bounds.position
	label.size = bounds.size
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	return label


func _lock_at(point: Vector2) -> void:
	var icon := TextureRect.new()
	icon.texture = LOCK
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.position = point - Vector2(18, 18)
	icon.size = Vector2(36, 36)
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(icon)


func _verify(capture: bool) -> void:
	await get_tree().process_frame
	var actual: Array[int] = []
	for label in _samples:
		actual.append(label.get_line_count())
		if label.get_line_count() != label.get_visible_line_count():
			push_error("Clipped chapter caption: " + label.text)
			get_tree().quit(1)
			return
	var expected: Array[int] = [1, 1, 1, 2]
	if actual != expected:
		push_error("Unexpected chapter wrapping: " + str(actual))
		get_tree().quit(1)
		return
	for box: StyleBoxTexture in [CHAPTER, BRANCH, CURRENT]:
		if box.texture.get_size() != Vector2(438, CARD_HEIGHT):
			get_tree().quit(1)
			return
	if capture:
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		var screenshot := get_viewport().get_texture().get_image()
		var destination := ProjectSettings.globalize_path("res://../章节卡片_第02版_预览.png").simplify_path()
		if screenshot.get_size() != Vector2i(1280, 960) or screenshot.save_png(destination) != OK:
			get_tree().quit(1)
			return
	print("PASS three styles, four complete chapter captions with line counts ", actual, " and one lock-only panel.")
	get_tree().quit()
