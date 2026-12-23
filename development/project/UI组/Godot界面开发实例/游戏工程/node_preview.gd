extends Panel

const Story = preload("res://story.gd")
const PREVIEW_SIZE := Vector2(352.0, 246.0)
const BACKGROUND = preload("res://assets/background.png")
const PORTRAITS := {
	"asuka": preload("res://assets/asuka.png"),
	"asuka_smile": preload("res://assets/asuka_alt.png"),
}
const ACCENT := Color(1.0, 0.84, 0.68)
const CHARS_PER_SECOND := 48.0
const LINE_HOLD_SECONDS := 1.25
const TERMINAL_LEAD_IN := 2

enum AfterLines { HOLD, CHOICE, ENDING }

var _scene: Control
var _portrait: TextureRect
var _dialogue: Panel
var _speaker: Label
var _message: Label
var _choice: Panel
var _ending: Panel
var _ending_title: Label
var _locked: Control
var _lines: Array = []
var _line_index := 0
var _line_elapsed := 0.0
var _line_duration := 0.0
var _after_lines := AfterLines.HOLD
var _route := ""


func _ready() -> void:
	size = PREVIEW_SIZE
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_stylebox_override("panel",
		_panel_style(Color(0.047, 0.062, 0.086), Color(0.75, 0.64, 0.52), 6, 9))

	_scene = Control.new()
	_scene.clip_contents = true
	_place(self, _scene, "Scene", Rect2(5, 5, 342, 236))
	_add_texture(_scene, "Background", Rect2(0, 0, 342, 236),
		BACKGROUND, TextureRect.STRETCH_KEEP_ASPECT_COVERED)
	_portrait = _add_texture(_scene, "Portrait", Rect2(169, 9, 161, 192),
		null, TextureRect.STRETCH_KEEP_ASPECT_CENTERED)

	var dark := _panel_style(Color(0.05, 0.07, 0.10, 0.96), Color(0.64, 0.55, 0.47, 0.77), 6)
	var badge := _add_panel(_scene, "Badge", Rect2(9, 8, 80, 26), dark)
	var badge_label := _add_label(badge, "Label", Rect2(0, 0, 80, 26), 13, "静音预览")
	badge_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	badge_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	badge_label.add_theme_color_override("font_color", ACCENT)

	_dialogue = _add_panel(self, "Dialogue", Rect2(11, 153, 330, 82), dark)
	_speaker = _add_label(_dialogue, "Speaker", Rect2(11, 5, 308, 20), 14)
	_speaker.add_theme_color_override("font_color", ACCENT)
	_message = _add_label(_dialogue, "Message", Rect2(11, 26, 308, 50), 16)
	_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_message.visible_characters_behavior = TextServer.VC_CHARS_AFTER_SHAPING
	_message.clip_text = true

	_choice = _add_panel(self, "Choice", Rect2(16, 93, 264, 141), dark)
	var question := _add_label(_choice, "Question", Rect2(12, 10, 240, 24), 18,
		"和明日香走哪条路？")
	question.add_theme_color_override("font_color", ACCENT)
	var option_style := _panel_style(Color(0.17, 0.20, 0.25), Color(0.53, 0.48, 0.43), 5)
	for index in Story.ROUTE_ORDER.size():
		var route := Story.ROUTE_ORDER[index]
		var option := _add_panel(_choice, "Option%d" % (index + 1),
			Rect2(12, 44 + 43 * index, 240, 34), option_style)
		var label := _add_label(option, "Label", Rect2(10, 0, 220, 34), 16,
			"%d    %s" % [index + 1, Story.ROUTES[route]["choice"]])
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER

	_ending = _add_panel(self, "Ending", Rect2(16, 127, 232, 108), dark)
	var over := _add_label(_ending, "Over", Rect2(12, 12, 208, 22), 14, "短篇完")
	over.add_theme_color_override("font_color", ACCENT)
	_ending_title = _add_label(_ending, "Title", Rect2(12, 38, 208, 53), 24)

	_locked = Control.new()
	_place(self, _locked, "Locked", Rect2(148, 93, 56, 60))
	var lock_body := _panel_style(Color(0.16, 0.13, 0.11), ACCENT, 5)
	lock_body.set_border_width_all(2)
	_locked.draw.connect(_draw_lock.bind(lock_body))

	stop()


func start(stage_key: String, unlocked: bool = true) -> bool:
	stop()
	var near_terminal := false
	match stage_key:
		"Common":
			pass
		"Fork":
			near_terminal = true
			_after_lines = AfterLines.CHOICE
		"Alley", "AlleyEnd":
			_route = Story.ROUTE_ORDER[0]
		"Station", "StationEnd":
			_route = Story.ROUTE_ORDER[1]
		_:
			return false

	if not unlocked:
		_locked.show()
		show()
		return true

	if stage_key.ends_with("End"):
		near_terminal = true
		_after_lines = AfterLines.ENDING

	_lines = Story.OPENING if _route.is_empty() else Story.ROUTES[_route]["lines"]
	if _lines.is_empty():
		return false

	_line_index = maxi(0, _lines.size() - TERMINAL_LEAD_IN) if near_terminal else 0
	# Carry forward the expression already on screen at this excerpt's start.
	var portrait_key := ""
	if not _route.is_empty():
		for line: Dictionary in Story.OPENING:
			portrait_key = line.get("portrait", portrait_key)
	for index in _line_index:
		portrait_key = _lines[index].get("portrait", portrait_key)
	_portrait.texture = PORTRAITS.get(portrait_key)

	_scene.show()
	_dialogue.show()
	_show_line()
	show()
	set_process(true)
	return true


func stop() -> void:
	set_process(false)
	hide()
	_lines = []
	_line_index = 0
	_after_lines = AfterLines.HOLD
	_route = ""
	_scene.hide()
	_portrait.texture = null
	_dialogue.hide()
	_speaker.text = ""
	_message.text = ""
	_choice.hide()
	_ending.hide()
	_ending_title.text = ""
	_locked.hide()


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		stop()
		return
	_line_elapsed += delta
	_message.visible_characters = mini(_message.text.length(), int(_line_elapsed * CHARS_PER_SECOND))
	if _line_elapsed < _line_duration:
		return

	if _line_index + 1 < _lines.size():
		_line_index += 1
		_show_line()
		return

	_message.visible_characters = -1
	match _after_lines:
		AfterLines.CHOICE:
			_dialogue.hide()
			_choice.show()
		AfterLines.ENDING:
			_dialogue.hide()
			_ending_title.text = Story.ROUTES[_route]["ending"]
			_ending.show()
	set_process(false)


func _show_line() -> void:
	var line: Dictionary = _lines[_line_index]
	if line.has("portrait"):
		_portrait.texture = PORTRAITS.get(line["portrait"])
	_speaker.text = line.get("speaker", "")
	var narration := _speaker.text.is_empty()
	_speaker.visible = not narration
	_message.position.y = 7.0 if narration else 26.0
	_message.size.y = 69.0 if narration else 50.0
	_message.text = line["text"]
	_message.visible_characters = 0
	_line_elapsed = 0.0
	_line_duration = _message.text.length() / CHARS_PER_SECOND + LINE_HOLD_SECONDS


func _draw_lock(body: StyleBoxFlat) -> void:
	_locked.draw_arc(Vector2(28, 23), 13, PI, TAU, 24, ACCENT, 3.0, true)
	_locked.draw_line(Vector2(15, 23), Vector2(15, 30), ACCENT, 3.0, true)
	_locked.draw_line(Vector2(41, 23), Vector2(41, 30), ACCENT, 3.0, true)
	_locked.draw_style_box(body, Rect2(7, 27, 42, 28))
	_locked.draw_circle(Vector2(28, 38), 2.8, ACCENT, true, -1.0, true)
	_locked.draw_line(Vector2(28, 39), Vector2(28, 46), ACCENT, 2.5, true)


func _place(parent: Control, child: Control, name_: String, rect: Rect2) -> void:
	child.name = name_
	child.mouse_filter = Control.MOUSE_FILTER_IGNORE
	child.position = rect.position
	child.size = rect.size
	parent.add_child(child)


func _add_panel(parent: Control, name_: String, rect: Rect2, style: StyleBoxFlat) -> Panel:
	var panel := Panel.new()
	panel.add_theme_stylebox_override("panel", style)
	_place(parent, panel, name_, rect)
	return panel


func _add_label(parent: Control, name_: String, rect: Rect2, font_size: int, caption: String = "") -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	label.text = caption
	_place(parent, label, name_, rect)
	return label


func _add_texture(parent: Control, name_: String, rect: Rect2, texture: Texture2D,
		stretch: TextureRect.StretchMode) -> TextureRect:
	var view := TextureRect.new()
	view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	view.stretch_mode = stretch
	view.texture = texture
	_place(parent, view, name_, rect)
	return view


func _panel_style(fill: Color, border: Color, radius: int, shadow: int = 0) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = border
	style.set_border_width_all(1)
	style.set_corner_radius_all(radius)
	style.shadow_size = shadow
	style.shadow_color = Color(0.01, 0.014, 0.024, 0.72)
	style.shadow_offset = Vector2(0, 3)
	return style
