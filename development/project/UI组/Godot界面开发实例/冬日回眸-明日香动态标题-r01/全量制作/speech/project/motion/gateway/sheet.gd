extends Control
## The painting is a sibling. This page draws only in the margins, and yields
## every pixel to the original 4:3 canvas when the visitor hides the controls.

const Unlock := preload("res://motion/gateway/title_unlock.gd")
const Library := preload("res://motion/gateway/catalogue.gd")
const Titles := preload("res://overlay.gd")
const INK := Color("23445e")
const SUB := Color("4d6a7a")
const TEAL := Color("116d71")
const PALE := Color("dcf0ed")
const HAIRLINE := Color("b6d3d6")
const PAPER := Color("fffefaef")
const SOFT := Color("ffffff92")
const CLEAR := Color("ffffff00")
const VIEW := Rect2(380, 116, 1032, 774)
# Event art has no voice button. Keep 15 px clear of Replay at x = 967.
const CG_STATUS_WIDTH := 572
const STATUS_WIDTH := 430

var host
var book: Library
var search: LineEdit
var _progress: ColorRect
var _font: Font
var _hits: Array[Dictionary] = []
var _hover := ""
var _down := ""


static func ui_font() -> Font:
	var font := SystemFont.new()
	font.font_names = PackedStringArray(["Microsoft YaHei UI", "Microsoft YaHei", "Noto Sans CJK SC", "SimHei"])
	return font


func setup(owner_view: Control) -> void:
	host = owner_view
	book = host.book
	_font = ui_font()
	mouse_filter = MOUSE_FILTER_STOP
	search = LineEdit.new()
	search.name = "Search"
	search.position = Vector2(28, 116)
	search.size = Vector2(322, 52)
	search.placeholder_text = "搜索人物或图号    F"
	search.clear_button_enabled = true
	search.max_length = 100
	search.add_theme_font_override("font", _font)
	search.add_theme_font_size_override("font_size", 21)
	search.add_theme_color_override("font_color", INK)
	search.add_theme_color_override("font_placeholder_color", SUB)
	search.add_theme_color_override("caret_color", TEAL)
	search.add_theme_color_override("selection_color", TEAL)
	search.add_theme_color_override("clear_button_color", TEAL)
	search.add_theme_color_override("clear_button_color_pressed", INK)
	for style: String in ["normal", "focus"]:
		var tile := _box(PAPER, TEAL if style == "focus" else HAIRLINE, 12)
		tile.content_margin_left = 14
		tile.content_margin_right = 14
		search.add_theme_stylebox_override(style, tile)
	search.text_changed.connect(host.search_for)
	search.text_submitted.connect(host.submit_search)
	add_child(search)
	_progress = ColorRect.new()
	_progress.mouse_filter = MOUSE_FILTER_IGNORE
	_progress.position = Vector2(827, 954)
	_progress.size = Vector2(0, 3)
	_progress.color = Color("ffe7a8")
	_progress.hide()
	add_child(_progress)
	mouse_exited.connect(_clear_pointer)


func sync_voice() -> void:
	var audio: Dictionary = host.audio_info
	var active: bool = host.tab == "portraits" and not host.full and audio.get("active", false)
	if _progress.visible != active:
		_progress.visible = active
		queue_redraw()
	if active:
		# Only the small child changes when the cursor crosses a pixel.
		var px := roundi(118.0 * clampf(float(audio.elapsed) / float(audio.duration), 0.0, 1.0))
		if _progress.size.x != px:
			_progress.size.x = px


func _clear_pointer() -> void:
	_hover = ""
	_down = ""
	queue_redraw()


func _box(color: Color, edge: Color, radius: int) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = color
	if edge.a > 0:
		box.border_color = edge
		box.set_border_width_all(1)
	box.set_corner_radius_all(radius)
	return box


func _tile(r: Rect2, fill: Color, edge := CLEAR, radius := 10) -> void:
	draw_style_box(_box(fill, edge, radius), r)


func _text(r: Rect2, value: String, points := 22, color := INK, align := HORIZONTAL_ALIGNMENT_LEFT) -> void:
	var text := value
	var width := r.size.x
	if _font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x > width:
		var end := mini(64, text.length())
		while end > 1 and _font.get_string_size(text.left(end) + "…", HORIZONTAL_ALIGNMENT_LEFT, -1, points).x > width:
			end -= 1
		text = text.left(end) + "…"
	var base := roundf(r.get_center().y + (_font.get_ascent(points) - _font.get_descent(points)) * 0.5)
	draw_string(_font, Vector2(r.position.x, base), text, align, width, points, color)


func _hit(rect: Rect2, cmd: String) -> void:
	if not cmd.is_empty():
		_hits.append({"box": rect, "cmd": cmd})


func _button(r: Rect2, cmd: String, caption: String, active := false, points := 21, flat := false) -> void:
	var enabled := not cmd.is_empty()
	var over := enabled and _hover == cmd
	var fill := CLEAR if flat else SOFT
	var edge := CLEAR if flat else HAIRLINE
	var tint := INK if enabled else Color("728792")
	if active:
		fill = TEAL
		edge = CLEAR
		tint = Color.WHITE
	if over:
		fill = Color("0c626a") if active else PALE
		edge = TEAL
	if enabled and _down == cmd:
		fill = Color("295565") if active else Color("bddedc")
	_tile(r, fill, edge)
	_text(r.grow(-4), caption, points, tint, HORIZONTAL_ALIGNMENT_CENTER)
	_hit(r, cmd)


func _navigation() -> void:
	# Two strokes echo the open wing on the original menu.
	draw_polyline(PackedVector2Array([Vector2(28,45), Vector2(51,56), Vector2(64,70), Vector2(76,51), Vector2(104,33)]), TEAL, 3.2, true)
	draw_polyline(PackedVector2Array([Vector2(34,56), Vector2(54,65), Vector2(64,77), Vector2(81,58), Vector2(95,52)]), Color("87b5c1"), 2.0, true)
	_text(Rect2(119, 21, 218, 61), "鉴赏模式", 34)
	_button(Rect2(380, 26, 160, 54), "portraits", "人物立绘", host.tab == "portraits", 24, true)
	_button(Rect2(558, 26, 158, 54), "cg", "事件 CG", host.tab == "cg", 24, true)
	_button(Rect2(736, 26, 236, 54), "unlocks", "标题解锁模拟   U", host.tab == "unlocks", 23, true)
	_button(Rect2(1222, 26, 190, 54), "back", "返回标题   Esc")
	draw_line(Vector2(28, 98), Vector2(1412, 98), HAIRLINE, 1.0)


func _facet_points(key: String, caption: String) -> int:
	var points := 18 if caption.length() > 8 else 21
	if host.tab == "cg" and key == "actor":
		# The 187 px button keeps a 4 px inset on each side.
		while points > 17 and _font.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x > 179.0:
			points -= 1
	return points


func _facets() -> void:
	var fields: Array = Library.FIELDS[host.tab]
	var row := book.row()
	var portrait: bool = host.tab == "portraits"
	for i in fields.size():
		var key: String = fields[i]
		var y: int = 178 + 47 * i if portrait else 189 + 57 * i
		var h := 41 if portrait else 46
		var caption := book.caption(row.id, key) if not row.is_empty() else "—"
		_text(Rect2(28, y, 58, h), Library.LABEL[key], 21, SUB)
		var stem := "field:%d" % i
		_button(Rect2(83, y, 37, h), stem + ":-1", "‹", false, 29, true)
		_button(Rect2(122, y, 187, h), stem, caption, book.level == i, _facet_points(key, caption))
		_button(Rect2(312, y, 37, h), stem + ":1", "›", false, 29, true)
	if host.tab == "cg":
		_text(Rect2(28, 359, 320, 46), "Tab 换画组      ←  → 换差分", 20, SUB)
	draw_line(Vector2(28, 421), Vector2(350, 421), HAIRLINE, 1.0)
	var heading := "全部画面" if book.query.is_empty() else "搜索结果"
	if book.level >= 0:
		heading = Library.LABEL[fields[book.level]]
		_button(Rect2(235, 431, 114, 43), "list", "全部画面", false, 19, true)
	_text(Rect2(30,431,202,43), "%s  ·  %d" % [heading, book.choices.size()], 21, TEAL)


func _list() -> void:
	var portrait: bool = host.tab == "portraits"
	for slot in book.page_size:
		var at := book.start + slot
		if at >= book.choices.size():
			break
		var item: Variant = book.choices[at]
		var id: String = item if book.level < 0 else item.id
		var row: Dictionary = book.items[id]
		var key := book.code(id)
		var title := book.field(row, "actor")
		var part := book.caption(id, "pose") if portrait else book.event_title(row)
		if not part.is_empty() and part.to_upper() != key:
			title += "  ·  " + part
		var detail := book.caption(id, "face" if portrait else "variant")
		if portrait and book.field(row, "camera") != "标准":
			detail = book.field(row, "camera") + " · " + detail
		var active := id == book.current
		if book.level >= 0:
			title = item.text
			detail = "%d 幅" % item.count if book.level + 1 < Library.FIELDS[host.tab].size() else ""
			if title.to_upper() == key:
				key = "第 %d 幅" % (at + 1)
		elif detail.to_upper() == key:
			detail = ""
		var area := Rect2(28, 485 + 73 * slot, 322, 66)
		var action := "pick:" + id
		var hot := _hover == action
		_tile(area, PALE if active else PAPER if hot else CLEAR, TEAL if hot else CLEAR)
		if active:
			_tile(Rect2(area.position + Vector2(0, 9), Vector2(5, 48)), TEAL, CLEAR, 2)
		_text(Rect2(area.position + Vector2(14, 3), Vector2(290, 31)), title, 20, TEAL if active else INK)
		var caption := key if detail.is_empty() else detail + "   ·   " + key
		_text(Rect2(area.position + Vector2(14, 33), Vector2(290, 28)), caption, 17, SUB)
		_hit(area, action)
	if book.choices.is_empty():
		_text(Rect2(28,500,322,72),"没有找到相符的画面",21,SUB,HORIZONTAL_ALIGNMENT_CENTER)
	var pages := ceili(float(book.choices.size()) / book.page_size)
	var now := floori(float(book.start) / book.page_size) + 1 if pages > 0 else 0
	_button(Rect2(28, 935, 99, 47), "page:-1", "上一页", false, 20)
	_text(Rect2(128,935,120,47), "%d / %d" % [now, pages], 19, SUB, HORIZONTAL_ALIGNMENT_CENTER)
	_button(Rect2(250, 935, 100, 47), "page:1", "下一页", false, 20)
	if portrait and not _hover.begins_with("field:"):
		var can: bool = host.can_listen()
		var repeat_on: bool = host.repeat_voice
		var prompt := "循环试听  开  T" if repeat_on else "循环试听  关  T"
		if repeat_on and not can:
			prompt = "循环待命  T"
		_button(Rect2(28,999,184,44), "repeat" if can or repeat_on else "", prompt, repeat_on and can, 19)
		_text(Rect2(217,995,133,52), "滚轮翻页", 19, SUB, HORIZONTAL_ALIGNMENT_CENTER)
		return
	var hint := "点击分类展开 · 滚轮翻页"
	if _hover.begins_with("field:"):
		var index := int(_hover.get_slice(":", 1))
		var shortcuts := ["↑ ↓  切换人物", "Q E  切换衣装", "C  切换景别", "Tab  切换姿势", "← →  切换表情"] if portrait else ["↑ ↓  切换人物", "Tab  切换画组", "← →  切换差分"]
		if index < shortcuts.size():
			hint = shortcuts[index]
	_text(Rect2(28, 995, 322, 52), hint, 19, SUB, HORIZONTAL_ALIGNMENT_CENTER)


# Preserve the original line whenever it fits. Long portrait codes keep the
# same text size and the same box, with one extra line only when necessary.
func _status_lines(status: String, who: String, key: String, info: Dictionary, paused: bool, portrait: bool) -> PackedStringArray:
	var summary := "%s   ·   %s   /   %s" % [status, who, key]
	var first := ""
	var second := key
	if info.get("pose_pending", false):
		var shown := book.code(str(info.get("id", "")))
		var hint := "单步或继续" if paused else "换姿"
		summary = "%s → %s    %s" % [shown, key, hint]
		first = shown
		second = "→ %s  %s" % [key, hint]
	elif paused and float(info.get("expression_mix", 1.0)) < 1.0:
		summary = "切换表情  ·  %s    单步或继续" % key
		first = "切换表情    单步或继续"
	if not portrait or _font.get_string_size(summary, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x <= STATUS_WIDTH:
		return PackedStringArray([summary])
	if first.is_empty():
		summary = "%s·%s / %s" % [status, who, key]
		if _font.get_string_size(summary, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x <= STATUS_WIDTH:
			return PackedStringArray([summary])
		first = "%s   ·   %s" % [status, who]
	return PackedStringArray([first, second])


func _controls() -> void:
	var portrait: bool = host.tab == "portraits"
	var row := book.row()
	if row.is_empty() or host._stage == null:
		_tile(VIEW, PAPER, HAIRLINE, 3)
		_text(VIEW, "此分类暂无可浏览的画面", 28, SUB, HORIZONTAL_ALIGNMENT_CENTER)
		return
	_hit(VIEW, "full")
	var status: String = "原画" if host.original else "动态"
	if not host.original and host.stage_info.get("mode") == "static":
		status = "原画"
	var who := book.field(row, "actor")
	if not portrait and not book.event_title(row).is_empty():
		who = book.event_title(row)
	var key := book.code(book.current)
	if not host.stage_info.get("ready", false) and not str(host.stage_info.get("error", "")).is_empty():
		status = "加载失败"
	elif host.stage_info.get("loading", false):
		status = "载入中"
	var lines := _status_lines(status, who, key, host.stage_info, host.paused, portrait)
	# Leave room for the second line of underscores inside y = 908..962.
	var line_h := 55.0 if lines.size() == 1 else 26.0
	for i in lines.size():
		_text(Rect2(380, 908 + line_h * i, STATUS_WIDTH if portrait else CG_STATUS_WIDTH, line_h), lines[i], 22)
	if portrait:
		var voice: bool = host.trial.voice
		var available: bool = host.audio_info.get("available", false)
		var caption := "原声开  V" if voice else "原声关  V"
		_button(Rect2(815,908,142,55), "voice" if available else "", caption if available else "暂无配音", voice and available, 20)
		if _progress.visible:
			draw_line(Vector2(827,955.5), Vector2(945,955.5), Color("ffffff55"), 3.0)
	_button(Rect2(967,908,123,55), "replay", "再听  R" if portrait and host.line_finished() else "重播  R")
	_button(Rect2(1100,908,161,55), "original", "返回动态  F2" if host.original else "对照原画  F2", host.original, 20)
	_button(Rect2(1271,908,141,55), "full", "隐藏  H")
	_button(Rect2(380,981,105,57), "previous", "上一张")
	_button(Rect2(495,981,105,57), "next", "下一张")
	_button(Rect2(610,981,116,57), "auto", "连播  A", host.automatic)
	_button(Rect2(736,981,128,57), "pause", "继续  F4" if host.paused else "定格  F4", host.paused)
	_button(Rect2(874,981,103,57), "step", "单步  .")
	_button(Rect2(987,981,145,57), "pose", "换姿  Tab" if portrait else "画组  Tab")
	var kind := "表情" if portrait else "差分"
	_button(Rect2(1142,981,130,57), "face_prev", "←  " + kind)
	_button(Rect2(1282,981,130,57), "face_next", kind + "  →")


func _simulation() -> void:
	var opened := Unlock.unlocked(host.trial.endings)
	_text(Rect2(126,124,620,66), "选择已通关的本篇结局", 32)
	_text(Rect2(126,187,900,42), "只在本次试演中模拟进度。普通选景仍可浏览全部十五景。", 22, SUB)
	_text(Rect2(834,134,184,50), "已解锁  %d / 15" % opened.size(), 22, TEAL)
	_button(Rect2(1020,134,155,50), "all", "全部通关")
	_button(Rect2(1187,134,126,50), "none", "清空")
	for i in Unlock.HEROES.size():
		var y := 255 + i * 81
		var id: String = Unlock.HEROES[i]
		var completed: bool = host.trial.endings.get(id, false)
		if host.mark == i:
			_tile(Rect2(102,y+10,6,42), TEAL, CLEAR, 3)
		_button(Rect2(126,y,341,62), "ending:" + id, Unlock.NAMES[i] + ("     已通关" if completed else "     未通关"), completed, 22)
		for j in 2:
			var n := i * 2 + j
			var scene: String = Unlock.SCENES[n]
			var title: String = Titles.SCENES[n]
			var enabled := scene in opened
			_button(Rect2(491 + 422 * j,y,400,62), "title:" + scene if enabled else "", title + ("   进入" if enabled else "   未解锁"), false, 22)
	var group := "tl2_bg1" in opened
	_tile(Rect2(126,839,1187,95), PALE, CLEAR, 15)
	_text(Rect2(152,852,694,68), "通关羽田小鸠的本篇结局，还可解锁四人景。", 24, TEAL)
	_button(Rect2(913,855,383,62), "title:tl2_bg1" if group else "", "初晴 · 四人    " + ("进入" if group else "未解锁"), group, 23)
	_text(Rect2(126,962,1187,66), "↑ ↓  选择角色      回车  切换通关      ← →  打开对应标题      G  四人景      L  返回鉴赏", 21, SUB, HORIZONTAL_ALIGNMENT_CENTER)


func _draw() -> void:
	_hits.clear()
	if host == null:
		return
	if host.full:
		_hit(Rect2(Vector2.ZERO, size), "full")
		return
	_navigation()
	if host.tab == "unlocks":
		_simulation()
		return
	_facets()
	_list()
	_controls()


func _at(p: Vector2) -> String:
	for action in _hits:
		if action.box.has_point(p):
			return action.cmd
	return ""


func _gui_input(event: InputEvent) -> void:
	if not event is InputEventMouse:
		return
	var key := _at(event.position)
	if event is InputEventMouseMotion:
		if _hover != key:
			_hover = key
			mouse_default_cursor_shape = CURSOR_POINTING_HAND if not key.is_empty() and not host.full else CURSOR_ARROW
			queue_redraw()
		return
	if not event is InputEventMouseButton:
		return
	accept_event()
	if event.pressed:
		host.end_search()
		match event.button_index:
			MOUSE_BUTTON_RIGHT:
				host.command("back")
			MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
				var prev: bool = event.button_index == MOUSE_BUTTON_WHEEL_UP
				if event.position.x < 364.0 and not host.full:
					host.command("page:-1" if prev else "page:1")
				else:
					host.command("previous" if prev else "next")
			MOUSE_BUTTON_LEFT:
				_down = key
				queue_redraw()
	elif event.button_index == MOUSE_BUTTON_LEFT:
		var take: bool = _down == key and not event.canceled
		_down = ""
		if take and not key.is_empty():
			host.command(key)
		queue_redraw()
