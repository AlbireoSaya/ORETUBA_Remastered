extends Panel

const H := preload("res://formal/ui/h12.gd")
const PREVIEW_SIZE := Vector2(298., 269.)
const CHARS_PER_SECOND := 42.0
const Presentation = preload("res://formal/presentation.gd")
const AgeRating = preload("res://formal/age_rating.gd")
const ChapterRestore = preload("res://formal/chapter_av_restore.gd")
const PreludePicture := preload("res://formal/prelude_flow_picture.gd")
const SpeakerDisplay := preload("res://formal/speaker_display.gd")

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
var _owns_preview := Callable()
var _prepare_frame := Callable()


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	size = PREVIEW_SIZE
	var shell := H.box(Color("#fffbf1"),Color("#ad9c81"),1,0,16)
	shell.shadow_offset = Vector2(0,7)
	shell.shadow_color = Color("#1423364a")
	add_theme_stylebox_override("panel",shell)
	_scene = Control.new()
	_scene.clip_contents = true
	_place(self,_scene,"Scene",Rect2(12,12,274,166))
	_held_prelude_picture = TextureRect.new()
	_held_prelude_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_held_prelude_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_place(_scene, _held_prelude_picture, "PreludeReadPicture", Rect2(Vector2.ZERO, _scene.size))
	_dialogue = Panel.new()
	_dialogue.clip_contents = true
	_dialogue.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
	_place(self,_dialogue,"Dialogue",Rect2(12,180,274,80))
	_speaker = _label(_dialogue,"Speaker",Rect2(0,0,274,22),17)
	H.font(_speaker,17,H.MUTED)
	_message = RichTextLabel.new()
	H.font(_message,19,H.INK)
	_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_message.visible_characters_behavior = TextServer.VC_CHARS_AFTER_SHAPING
	_message.scroll_active = true
	_message.get_v_scroll_bar().modulate.a = 0.0
	_place(_dialogue,_message,"Message",Rect2(0,24,274,54))
	var badge := Panel.new()
	badge.add_theme_stylebox_override("panel",H.box(Color("#fffbf1ed"),H.RULE,1,1))
	_place(self,badge,"Badge",Rect2(17,17,78,24))
	H.label(badge,"静音预览",Rect2(0,0,78,24),14,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_CENTER)
	_locked = Control.new()
	_place(self,_locked,"Locked",Rect2(12,12,274,55))
	H.pic(_locked,H.icon("lock",27),Rect2(39,14,27,27),H.MUTED)
	H.label(_locked,"暂无已读画面",Rect2(78,0,189,55),21,H.MUTED)
	RenderingServer.frame_pre_draw.connect(_before_draw)
	stop()


func configure(data_root: String, program_owner: Object = null, chapter_restore: ChapterRestore = null) -> void:
	if is_instance_valid(_stage):
		stop()
		_scene.remove_child(_stage)
		_stage.queue_free()
		_stage = null
	_data_root = data_root
	_program_owner = weakref(program_owner) if is_instance_valid(program_owner) else null
	if chapter_restore == null:
		_chapter_restore = ChapterRestore.new()
		_chapter_restore.configure(data_root, false)
	else:
		_chapter_restore = chapter_restore


func start(locked: bool, frames: Array, empty_message: String, owns_preview: Callable,
		prepare_frame := Callable()) -> void:
	stop()
	_owns_preview = owns_preview
	_prepare_frame = prepare_frame
	var title: Control = get_node("ChapterTitle")
	var heading := title.size.y if title.visible else 0.
	title.position.y = 180.
	_dialogue.position.y = title.position.y+heading
	size = PREVIEW_SIZE+Vector2(0,heading)
	if locked:
		title.hide()
		size.y = 79.
		_locked.show()
		show()
		return
	_scene.show()
	_dialogue.show()
	$Badge.show()
	_frames = frames
	if _show_frame():
		show()
		H.fade_in(self,.18)
		set_process(true)
	elif _owns_preview.is_valid() and _owns_preview.call():
		_scene.hide()
		$Badge.hide()
		title.position.y = 8.
		_dialogue.position.y = 8.+heading
		size.y = 67.+heading
		_message.visible_characters = -1
		_message.text = empty_message
		_speaker.hide()
		_message.position.y = 7.0
		show()


func stop() -> void:
	set_process(false)
	hide()
	_scene.hide()
	_dialogue.hide()
	_locked.hide()
	$Badge.hide()
	_owns_preview = Callable()
	_prepare_frame = Callable()
	_frames = []
	_index = 0
	_speaker.text = ""
	_message.text = ""
	_held_prelude_picture.texture = null
	_held_prelude_picture.hide()
	if is_instance_valid(_stage):
		if _stage.visible:
			_stage.clear_presentation()
		_stage.hide()


func _process(delta: float) -> void:
	if not _owns_preview.call():
		stop()
		return
	_elapsed += delta
	var visible_count := mini(_message.text.length(), int(_elapsed * CHARS_PER_SECOND))
	_message.visible_characters = visible_count
	if visible_count > 0:
		var displayed_line := _message.get_character_line(visible_count - 1)
		_message.scroll_to_line(maxi(0, displayed_line - 1))
	if _elapsed < _duration:
		return
	_index += 1
	if not _show_frame() and _owns_preview.is_valid():
		_message.visible_characters = -1
		set_process(false)


func _before_draw() -> void:
	# A native motion can arrive between processing the frame and drawing it.
	# Suppress the old card at submission and retire the stage on the next tick.
	if is_visible_in_tree() and not _owns_preview.call():
		hide()
		set_process(true)


func _show_frame() -> bool:
	var frame: Dictionary
	while _index < _frames.size():
		if not _owns_preview.call():
			stop()
			return false
		frame = _prepare_frame.call(_frames[_index]) if _prepare_frame.is_valid() else _frames[_index]
		if not frame.is_empty():
			break
		_index += 1
	if frame.is_empty():
		return false
	if not _owns_preview.call():
		stop()
		return false
	_frames[_index] = frame
	if frame.has("presentation") and not is_instance_valid(_stage):
		_prepare_stage()
		if not _owns_preview.call():
			stop()
			return false
	_held_prelude_picture.texture = PreludePicture.texture(frame["picture"]) if frame.has("picture") else null
	_held_prelude_picture.visible = _held_prelude_picture.texture != null
	if is_instance_valid(_stage):
		var owner_view = _program_owner.get_ref() if _program_owner != null else null
		_stage._stage.set_all_ages(owner_view._stage.all_ages if owner_view != null else AgeRating.saved_preference())
		var reference: Dictionary = frame.get("reference", {})
		var presentation := _chapter_restore.repair(frame.get("presentation", {}), reference)
		var stage_restored := frame.has("presentation") and _stage.restore(presentation, false, {}, reference)
		if not stage_restored:
			_stage.clear_presentation()
		_stage.visible = stage_restored
	_speaker.text = SpeakerDisplay.label(frame["speaker"])
	_speaker.visible = not _speaker.text.is_empty()
	_message.position.y = 23.0 if _speaker.visible else 7.0
	_message.size.y = 55.0 if _speaker.visible else 71.0
	_message.text = frame["text"]
	_message.visible_characters = 0
	_message.scroll_to_line(0)
	_elapsed = 0.0
	_duration = maxf(1.55, _message.text.length() / CHARS_PER_SECOND + 1.15)
	if _owns_preview.call():
		return true
	stop()
	return false


func _prepare_stage() -> void:
	_stage = Presentation.new()
	_stage.hide()
	# Match the actual playing field, then fit it inside the preview.
	# Frame.fill would offset this nested miniature a second time.
	_place(_scene,_stage,"Stage",Rect2(Vector2.ZERO,H.Frame.bounds(self).size))
	H.Frame.watch(_stage, _fit_stage)
	if not _stage.configure_bookmark_preview(_data_root, null if _program_owner == null else _program_owner.get_ref()):
		_scene.remove_child(_stage)
		_stage.queue_free()
		_stage = null


func _fit_stage() -> void:
	_stage.size = H.Frame.bounds(self).size
	_stage.scale = Vector2.ONE * minf(_scene.size.x/_stage.size.x, _scene.size.y/_stage.size.y)
	_stage.position = (_scene.size - _stage.size * _stage.scale) * 0.5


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
