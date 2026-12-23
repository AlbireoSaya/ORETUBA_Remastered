extends Control

const CHAPTER = preload("res://flowchart_art/styleboxes/chapter.tres")
const BRANCH = preload("res://flowchart_art/styleboxes/branch.tres")
const CURRENT = preload("res://flowchart_art/styleboxes/current.tres")
const ROUTE = preload("res://flowchart_art/styleboxes/route.tres")
const LOCK_ICON = preload("res://flowchart_art/textures/marker_lock.png")
const CURRENT_ICON = preload("res://flowchart_art/textures/marker_current.png")

const INK := Color("#263754")
const PAPER := Color("#f4e9d5")
const RED := Color("#aa4833")
const RULE := Color("#877963")
const QUIET := Color("#6b6152")
const FROM := Rect2(401, 203, 478, 60)
const SPLIT := Rect2(453, 332, 374, 60)
const ON_ROUTE := Rect2(221, 521, 326, 60)
const LOCKED := Rect2(733, 521, 326, 60)
const MERGE := Rect2(513, 707, 254, 56)
const ROUTE_TAG := Rect2(890, 79, 302, 45)

var _font := SystemFont.new()
var _layout_valid := true


func _ready() -> void:
	_font.font_names = PackedStringArray(["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"])
	_caption("流程图", Rect2(86, 59, 380, 67), 48, INK, HORIZONTAL_ALIGNMENT_LEFT)
	_plate(ROUTE, ROUTE_TAG)
	_caption("前奏诗", Rect2(909, 79, 155, 43), 20, INK, HORIZONTAL_ALIGNMENT_LEFT)
	_caption("路线", Rect2(1151, 80, 38, 42), 15, PAPER)
	_node_caption(CHAPTER, FROM, "“你身边的万事屋”成田工务店")
	_node_caption(BRANCH, SPLIT, "欢迎光临，小丫头大人")
	_node_caption(CURRENT, ON_ROUTE, "契合度检查成功", PAPER, CURRENT_ICON)
	_plate(CHAPTER, LOCKED)
	_marker(LOCK_ICON, Rect2(LOCKED.get_center() - Vector2(16, 16), Vector2(32, 32)))
	_node_caption(CHAPTER, MERGE, "推开式的温柔")
	_marker(CURRENT_ICON, Rect2(489, 825, 24, 24), INK)
	_caption("当前位置", Rect2(520, 821, 115, 32), 18, QUIET, HORIZONTAL_ALIGNMENT_LEFT)
	_marker(LOCK_ICON, Rect2(662, 825, 24, 24))
	_caption("未解锁", Rect2(692, 821, 100, 32), 18, QUIET, HORIZONTAL_ALIGNMENT_LEFT)

	var args := OS.get_cmdline_user_args()
	if args.has("--capture"):
		get_window().set_flag(Window.FLAG_NO_FOCUS, true)
	if args.has("--verify") or args.has("--capture"):
		_verify.call_deferred(args.has("--capture"))


func _draw() -> void:
	draw_rect(Rect2(0, 0, 1280, 960), Color("#e6dbca"))
	draw_rect(Rect2(37, 35, 1206, 890), Color("#f6eddd"))
	draw_rect(Rect2(37, 35, 1206, 890), Color("#aba08e"), false, 1)
	draw_line(Vector2(85, 150), Vector2(1192, 150), Color("#b1a18b"), 1)
	draw_line(Vector2(85, 815), Vector2(1192, 815), Color("#c4b299"), 1)
	draw_line(Vector2(640, FROM.end.y), Vector2(640, SPLIT.position.y), RULE, 2)
	draw_polyline(PackedVector2Array([Vector2(640, SPLIT.end.y), Vector2(640, 453), Vector2(384, 453), Vector2(384, ON_ROUTE.position.y)]), RED, 2, true)
	draw_polyline(PackedVector2Array([Vector2(384, ON_ROUTE.end.y), Vector2(384, 650), Vector2(640, 650), Vector2(640, MERGE.position.y)]), RULE, 2, true)
	draw_circle(Vector2(640, 453), 4, RED, true, -1, true)
	draw_circle(Vector2(640, 650), 3, RULE, true, -1, true)


func _plate(style: StyleBoxTexture, bounds: Rect2) -> void:
	var panel := Panel.new()
	panel.position = bounds.position
	panel.size = bounds.size
	panel.add_theme_stylebox_override("panel", style)
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(panel)
	_layout_valid = _layout_valid and panel.size == bounds.size


func _node_caption(style: StyleBoxTexture, bounds: Rect2, title: String, ink: Color = INK, icon: Texture2D = null) -> void:
	_plate(style, bounds)
	var left := style.get_margin(SIDE_LEFT)
	var right := style.get_margin(SIDE_RIGHT) + (33.0 if icon else 0.0)
	_caption(title, Rect2(bounds.position + Vector2(left, 0), bounds.size - Vector2(left + right, 3)), 25, ink)
	if icon:
		_marker(icon, Rect2(bounds.end.x - 43, bounds.position.y + (bounds.size.y - 27) * 0.5, 27, 27))


func _caption(title: String, bounds: Rect2, pixels: int, ink: Color, alignment: HorizontalAlignment = HORIZONTAL_ALIGNMENT_CENTER) -> void:
	var label := Label.new()
	label.text = title
	label.add_theme_font_override("font", _font)
	label.add_theme_font_size_override("font_size", pixels)
	label.add_theme_color_override("font_color", ink)
	label.horizontal_alignment = alignment
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.position = bounds.position
	label.size = bounds.size
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	_layout_valid = _layout_valid and _font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, pixels).x <= bounds.size.x


func _marker(texture: Texture2D, bounds: Rect2, tint := Color.WHITE) -> void:
	var icon := TextureRect.new()
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.texture = texture
	icon.self_modulate = tint
	icon.position = bounds.position
	icon.size = bounds.size
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(icon)


func _verify(capture: bool) -> void:
	for style: StyleBoxTexture in [CHAPTER, BRANCH, CURRENT, ROUTE]:
		var texture_size := style.texture.get_size()
		var center := texture_size - Vector2(
			style.get_texture_margin(SIDE_LEFT) + style.get_texture_margin(SIDE_RIGHT),
			style.get_texture_margin(SIDE_TOP) + style.get_texture_margin(SIDE_BOTTOM))
		_layout_valid = _layout_valid and center.x > 0 and center.y > 0
		print(style.resource_path, " ", texture_size, ", stretch center ", center)
	if not _layout_valid:
		push_error("Invalid flowchart panel or clipped title")
		get_tree().quit(1)
		return
	if capture:
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		var screenshot := get_viewport().get_texture().get_image()
		var destination := ProjectSettings.globalize_path("res://../流程图模块_排版示例_r02.png").simplify_path()
		if screenshot.get_size() != Vector2i(1280, 960) or screenshot.save_png(destination) != OK:
			get_tree().quit(1)
			return
	print("PASS: four nine-patch resources, six panel sizes and all captions fit.")
	get_tree().quit()
