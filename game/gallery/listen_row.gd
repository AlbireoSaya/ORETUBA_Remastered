extends Control
## A gallery row can be reused after it leaves the scroll window. Signals
## are connected once and use the index currently displayed by this row.
const D := preload("res://formal/ui/ending/paper.gd")
const H := preload("res://formal/ui/h12.gd")
const L := preload("res://formal/ui/ending/library.gd")
const HEART := Color("#bb7053")
const TEXT_WIDTH := 914
const TEXT_SIZE := 18
var index := -1
var play: Button
var star: Button
var _heading: Label
var _caption: Label
var _duration: Label
var _avatar: TextureRect
var _state: TextureRect
var _glow: TextureRect


static func voice_height(text: String) -> int:
	# Use the same fallback inside a long unbroken word as WORD_SMART.
	var measured := H.sans().get_multiline_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, TEXT_WIDTH, TEXT_SIZE, -1,
		TextServer.BREAK_MANDATORY | TextServer.BREAK_WORD_BOUND | TextServer.BREAK_ADAPTIVE)
	return maxi(105, ceili(measured.y * 1.3) + 72)


func install(voice: bool, choose: Callable, favorite: Callable) -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	play = D.control(self, "", Rect2(0, 0, size.x - 60, size.y), func(): choose.call(index),
		"", 20, H.INK, H.RED, Color("#cceaff80"))
	play.set_meta("ui_tone", "silent")
	if voice:
		_avatar = D.art(play, null, Rect2(17, 0, 58, 58), false)
		_heading = D.title(play, "", Rect2(90, 13, 915, 32), 19, H.INK, "sans", HORIZONTAL_ALIGNMENT_LEFT)
		# Set wrapping before the text. A long first line would otherwise
		# force the control to its unwrapped minimum width on creation.
		_caption = D.title(play, "", Rect2(90, 49, TEXT_WIDTH, size.y - 61),
			TEXT_SIZE, H.INK, "sans", HORIZONTAL_ALIGNMENT_LEFT)
		_caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_caption.add_theme_constant_override("line_spacing", 5)
		_state = H.pic(play, H.icon("start", 22), Rect2(size.x - 110, 0, 22, 22), H.INK)
	else:
		_heading = D.title(play, "", Rect2(21, 0, 37, size.y), 16, Color("#427190"), "roman", HORIZONTAL_ALIGNMENT_LEFT)
		_caption = D.title(play, "", Rect2(61, 3, 405, size.y - 6), 18, H.INK, "sans", HORIZONTAL_ALIGNMENT_LEFT)
		_duration = D.title(play, "", Rect2(476, 0, 68, size.y), 15, H.INK, "sans")
	star = D.tool(self, Rect2(size.x - 56, 0, 44, 44), func(): favorite.call(index), "heart", "", H.INK, 20, HEART)
	star.name = "Favorite"
	D.rule(self, 0, size.y - 1, size.x, true)


func bind_entry(idx: int, marked: bool) -> void:
	index = idx
	play.name = "Listen_%d" % index
	play.size.y = size.y
	star.position.y = size.y * .5 - 22
	get_node("Rule").position.y = size.y - 1
	set_favorite(marked)


func set_favorite(marked: bool) -> void:
	star.tooltip_text = "取消收藏" if marked else "收藏曲目"
	star.accessibility_name = star.tooltip_text
	star.icon = H.icon("heart_filled" if marked else "heart", 20)
	D.color_button(star, HEART if marked else H.INK, HEART)


func voice_line(speaker: String, line: String) -> void:
	var key := "bird"
	for cast: String in L.PEOPLE:
		if speaker == L.NAMES[cast] or speaker == D.SHORT[cast]:
			key = cast
			break
	_avatar.texture = H.sticker(key)
	_avatar.position.y = size.y * .5 - 29
	_state.position.y = size.y * .5 - 11
	_heading.text = speaker
	_caption.text = line
	_caption.size.y = size.y - 61
	play.accessibility_name = speaker + "　" + line


func track(title: String, duration: String, sources: String) -> void:
	_heading.text = "%02d" % (index + 1)
	_caption.text = title
	_caption.tooltip_text = title
	_duration.text = duration
	play.accessibility_name = title
	play.tooltip_text = title + "　·　" + sources


func highlight(selected: bool, playing: bool) -> void:
	if _state != null:
		_state.texture = H.icon("pause" if playing else "start", 22)
		selected = playing
	if selected and _glow == null:
		_glow = D.gradient(play, Rect2(Vector2.ZERO, size), Color("#c8e9ff"), Color("#edf9ff"))
		_glow.texture.width = 600
		_glow.texture.height = 1
		_glow.texture.fill_to = Vector2.RIGHT
		D.box(_glow, Rect2(0, 0, 4, size.y), Color("#1479ae"), Color.TRANSPARENT, 0, 1)
		play.move_child(_glow, 0)
	if _glow != null:
		_glow.visible = selected
		_glow.size = size
		_glow.get_child(0).size.y = size.y
