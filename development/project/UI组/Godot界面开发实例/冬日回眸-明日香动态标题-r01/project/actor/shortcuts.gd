extends Control

const Typeface := preload("res://art/studio.otf")
const PAPER := Color("f4f9ff")
const MINT := Color("b9f3e7")
const SHORTCUTS := [
	["", "表情"], ["Tab", "动作"], ["B", "眨眼"], ["F4", "定格"],
	["V", ""], ["R", "重播"], ["H", "隐藏"], ["Esc", "返回"]
]
var _paused := false
var _voice := false


func set_voice(value: bool) -> void:
	if _voice != value:
		_voice = value
		queue_redraw()


func set_paused(value: bool) -> void:
	if _paused != value:
		_paused = value
		queue_redraw()


func _plate(box: Rect2, fill: Color, edge: Color, corner: int) -> void:
	var panel := StyleBoxFlat.new()
	panel.bg_color = fill
	panel.border_color = edge
	panel.set_border_width_all(1)
	panel.set_corner_radius_all(corner)
	draw_style_box(panel, box)


func _caption(text: String, x: float, y: float, width: float, points: int, tint: Color) -> void:
	var baseline := y + (Typeface.get_ascent(points) - Typeface.get_descent(points)) * 0.5
	draw_string(Typeface, Vector2(x, roundf(baseline)), text, HORIZONTAL_ALIGNMENT_CENTER, width, points, tint)


func _speaker(p: Vector2) -> void:
	# The studio typeface is a subset. Use a speaker and its mute mark.
	var ink := MINT if _voice else PAPER
	var shape := PackedVector2Array()
	for v in [Vector2(-19,-5), Vector2(-12,-5), Vector2(-3,-12),
			Vector2(-3,12), Vector2(-12,5), Vector2(-19,5)]:
		shape.append(p + v)
	draw_colored_polygon(shape, ink)
	if _voice:
		for radius: float in [10.0, 17.0]:
			draw_arc(p + Vector2(-2,0), radius, -0.72, 0.72, 16, ink, 2.4, true)
	else:
		draw_line(p + Vector2(3,-6), p + Vector2(15,6), ink, 2.4, true)
		draw_line(p + Vector2(3,6), p + Vector2(15,-6), ink, 2.4, true)


func _draw() -> void:
	var y := size.y - 62.0
	var width := 134.0 * SHORTCUTS.size() + 28.0
	var x := (size.x - width) * 0.5
	_plate(Rect2(x, y - 31.0, width, 62), Color("14283edb"), Color("ffffff57"), 22)
	x += 23.0
	for i in SHORTCUTS.size():
		var key: String = SHORTCUTS[i][0]
		var label: String = "继续" if _paused and key == "F4" else SHORTCUTS[i][1]
		_plate(Rect2(x, y - 17.0, 54, 34), Color("abcff11a"), Color("d4fff15c"), 9)
		if i == 0:
			for side: float in [-1.0, 1.0]:
				var p := Vector2(x + 27.0 + 11.0 * side, y)
				draw_polyline(PackedVector2Array([p + Vector2(-4 * side, -6), p + Vector2(3 * side, 0), p + Vector2(-4 * side, 6)]), MINT, 2.5, true)
		else:
			_caption(key, x, y, 54.0, 20, MINT)
		if key == "V":
			_speaker(Vector2(x + 87.5, y))
		else:
			_caption(label, x + 61.0, y, 53.0, 22, PAPER)
		x += 134.0
