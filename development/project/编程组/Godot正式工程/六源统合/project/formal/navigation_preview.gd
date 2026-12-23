extends Panel

const PREVIEW_SIZE := Vector2(390.0, 278.0)
const ACCENT := Color(1.0, 0.84, 0.68)
const CHARS_PER_SECOND := 42.0
const Presentation = preload("res://formal/presentation.gd")
const ChapterRestore = preload("res://formal/chapter_av_restore.gd")
const PreludePicture := preload("res://formal/prelude_flow_picture.gd")

var _locked: Control
var _scene: Control
var _dialogue: Panel
var _speaker: Label
var _message: RichTextLabel
var _stage: Presentation
var _held_prelude_picture: TextureRect
var _data_root := ""
var _program_owner: WeakRef
var _chapter_restore := ChapterRestore.new()
var _frames: Array = []
var _index := 0
var _elapsed := 0.0
var _duration := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	size = PREVIEW_SIZE
	add_theme_stylebox_override("panel", _style(Color(0.047, 0.06, 0.082), ACCENT, 8, 8))
	_scene = Control.new()
	_scene.clip_contents = true
	_place(self, _scene, "Scene", Rect2(5, 5, 380, 216))
	var backdrop := ColorRect.new()
	backdrop.color = Color(0.025, 0.030, 0.042)
	_place(_scene, backdrop, "Backdrop", Rect2(Vector2.ZERO, _scene.size))
	_held_prelude_picture = TextureRect.new()
	_held_prelude_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_held_prelude_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_place(_scene, _held_prelude_picture, "PreludeReadPicture", Rect2(Vector2.ZERO, _scene.size))

	_dialogue = Panel.new()
	_dialogue.clip_contents = true
	_dialogue.add_theme_stylebox_override("panel", _style(Color(0.046, 0.063, 0.09, 0.96),
		Color(0.56, 0.51, 0.47), 6))
	_place(self, _dialogue, "Dialogue", Rect2(9, 191, 372, 78))
	_speaker = _label(_dialogue, "Speaker", Rect2(11, 2, 348, 20), 13)
	_speaker.add_theme_color_override("font_color", ACCENT)
	_message = RichTextLabel.new()
	_message.add_theme_font_size_override("normal_font_size", 15)
	_message.add_theme_font_override("normal_font", get_theme_default_font())
	_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_message.visible_characters_behavior = TextServer.VC_CHARS_AFTER_SHAPING
	_message.scroll_active = true
	_message.get_v_scroll_bar().modulate.a = 0.0
	_place(_dialogue, _message, "Message", Rect2(11, 23, 348, 52))

	var badge := Panel.new()
	badge.add_theme_stylebox_override("panel", _style(Color(0.04, 0.06, 0.09, 0.92),
		Color(0.57, 0.48, 0.40), 5))
	_place(self, badge, "Badge", Rect2(13, 13, 77, 24))
	var caption := _label(badge, "Caption", Rect2(0, 0, 77, 24), 12)
	caption.text = "静音预览"
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caption.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	caption.add_theme_color_override("font_color", ACCENT)

	_locked = Control.new()
	_place(self, _locked, "Locked", Rect2(166, 105, 58, 64))
	_locked.draw.connect(_draw_lock)
	stop()


func configure(data_root: String, program_owner: Object = null) -> void:
	_data_root = data_root
	_program_owner = weakref(program_owner) if is_instance_valid(program_owner) else null
	_chapter_restore.configure(data_root, false)


func start(locked: bool, frames: Array, empty_message := "暂无已读台词") -> void:
	stop()
	show()
	if locked:
		_locked.show()
		return
	_scene.show()
	_dialogue.show()
	$Badge.show()
	if frames.is_empty():
		_message.visible_characters = -1
		_message.text = empty_message
		_speaker.hide()
		_message.position.y = 7.0
		return
	if frames.any(func(frame: Dictionary) -> bool: return frame.has("presentation")):
		_prepare_stage()
	_frames = frames
	_show_frame()
	set_process(true)


func stop() -> void:
	set_process(false)
	hide()
	_scene.hide()
	_dialogue.hide()
	_locked.hide()
	$Badge.hide()
	_frames = []
	_index = 0
	_speaker.text = ""
	_message.text = ""
	_held_prelude_picture.texture = null
	_held_prelude_picture.hide()
	if is_instance_valid(_stage):
		_stage.hide()
		# The miniature is the only owner of this presentation instance.
		_scene.remove_child(_stage)
		_stage.queue_free()
		_stage = null


func _process(delta: float) -> void:
	_elapsed += delta
	var visible_count := mini(_message.text.length(), int(_elapsed * CHARS_PER_SECOND))
	_message.visible_characters = visible_count
	if visible_count > 0:
		var displayed_line := _message.get_character_line(visible_count - 1)
		_message.scroll_to_line(maxi(0, displayed_line - 1))
	if _elapsed < _duration:
		return
	_index += 1
	if _index < _frames.size():
		_show_frame()
	else:
		_message.visible_characters = -1
		set_process(false)


func _show_frame() -> void:
	var frame: Dictionary = _frames[_index]
	_held_prelude_picture.texture = PreludePicture.texture(frame["picture"]) if frame.has("picture") else null
	_held_prelude_picture.visible = _held_prelude_picture.texture != null
	if is_instance_valid(_stage):
		var reference: Dictionary = frame.get("reference", {})
		var presentation := _chapter_restore.repair(frame.get("presentation", {}), reference)
		_stage.hide()
		if frame.has("presentation") and _stage.restore(presentation, false, {}, reference):
			_stage.show()
		else:
			_stage.clear_presentation()
	_speaker.text = frame["speaker"]
	_speaker.visible = not _speaker.text.is_empty()
	_message.position.y = 23.0 if _speaker.visible else 7.0
	_message.size.y = 52.0 if _speaker.visible else 68.0
	_message.text = frame["text"]
	_message.visible_characters = 0
	_message.scroll_to_line(0)
	_elapsed = 0.0
	_duration = maxf(1.55, _message.text.length() / CHARS_PER_SECOND + 1.15)


func _prepare_stage() -> void:
	_stage = Presentation.new()
	_place(_scene, _stage, "Stage", Rect2(0, 0, 1280, 720))
	_stage.scale = Vector2.ONE * (380.0 / 1280.0)
	if not _stage.configure(_data_root, true, null if _program_owner == null else _program_owner.get_ref()):
		_scene.remove_child(_stage)
		_stage.queue_free()
		_stage = null


func _draw_lock() -> void:
	_locked.draw_arc(Vector2(29, 25), 13, PI, TAU, 24, ACCENT, 3.0, true)
	_locked.draw_line(Vector2(16, 25), Vector2(16, 32), ACCENT, 3.0, true)
	_locked.draw_line(Vector2(42, 25), Vector2(42, 32), ACCENT, 3.0, true)
	_locked.draw_style_box(_style(Color(0.16, 0.13, 0.11), ACCENT, 5), Rect2(8, 29, 42, 28))
	_locked.draw_circle(Vector2(29, 40), 2.8, ACCENT, true, -1.0, true)
	_locked.draw_line(Vector2(29, 40), Vector2(29, 48), ACCENT, 2.5, true)


func _place(parent: Control, child: Control, child_name: String, bounds: Rect2) -> void:
	child.name = child_name
	child.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(child)
	child.position = bounds.position
	child.size = bounds.size


func _label(parent: Control, child_name: String, bounds: Rect2, font_size: int) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	_place(parent, label, child_name, bounds)
	return label


func _style(fill: Color, border: Color, radius: int, shadow: int = 0) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = fill
	style.border_color = border
	style.set_border_width_all(1)
	style.set_corner_radius_all(radius)
	style.shadow_size = shadow
	style.shadow_color = Color(0.01, 0.014, 0.024, 0.75)
	return style
