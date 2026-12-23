extends Panel

const H := preload("res://formal/ui/h12.gd")
const SIDE_PADDING := 12.0
const VERTICAL_PADDING := 5.0

var _paragraph := TextParagraph.new()


func _ready() -> void:
	name = "ChapterTitle"
	mouse_filter = MOUSE_FILTER_IGNORE
	_paragraph.break_flags = TextServer.BREAK_MANDATORY | TextServer.BREAK_GRAPHEME_BOUND
	add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	hide()


func set_heading(caption: String, content_width: float, font_px: int) -> float:
	_paragraph.clear()
	if caption.is_empty():
		hide()
		return 0.0
	_paragraph.width = content_width - 2.0 * SIDE_PADDING
	_paragraph.add_string(caption, H.hui(), mini(21,font_px))
	var height := ceilf(_paragraph.get_size().y) + 2.0 * VERTICAL_PADDING
	size = Vector2(content_width, height)
	position = Vector2(0.0, 180.)
	show()
	queue_redraw()
	return height


func _draw() -> void:
	_paragraph.draw(get_canvas_item(), Vector2(SIDE_PADDING, VERTICAL_PADDING), H.RED)
